#!/usr/bin/env bash
# End-to-end check of the running API against the real warehouse and model files.
# Starts the dev server, waits until it answers, checks every endpoint, stops the server.
# Run from the repo root with the virtual environment active:  bash scripts/smoke_test.sh
# The expected numbers and customer ids come from the verified warehouse; update them
# if the warehouse or the models are rebuilt.
set -u
cd "$(dirname "$0")/../backend" || exit 1
PORT="${PORT:-8000}"
BASE="${BASE_URL:-http://127.0.0.1:$PORT}"   # set BASE_URL to test a server that is already running
LOG=/tmp/runserver.log
[ -n "${BASE_URL:-}" ] && LOG=/dev/null

SERVER_PID=""
if [ -z "${BASE_URL:-}" ]; then
  API_THROTTLE_RATE=100000/min EXPORT_THROTTLE_RATE=100000/min SCORING_THROTTLE_RATE=100000/min python manage.py runserver --noreload "$PORT" > "$LOG" 2>&1 &
  SERVER_PID=$!
  trap 'kill "$SERVER_PID" 2>/dev/null' EXIT
fi

echo "Waiting for the server (importing the ML libraries takes a few seconds)..."
ready=0
for _ in $(seq 1 60); do
  if curl -s -o /dev/null "$BASE/api/clv/?limit=1"; then ready=1; break; fi
  if [ -n "$SERVER_PID" ] && ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
  sleep 1
done
if [ "$ready" != 1 ]; then
  echo "FAIL: the server did not start. Log:"; tail -40 "$LOG"; exit 1
fi

fail=0
check() {  # check LABEL URL EXPECTED_STATUS [PYTHON_CONDITION_USING_d]
  local label="$1" url="$2" want="$3" cond="${4:-True}" out code body
  out=$(curl -s --max-time 120 -w $'\n%{http_code}' "$BASE$url")
  code="${out##*$'\n'}"
  body="${out%$'\n'*}"
  if [ "$code" != "$want" ]; then
    echo "FAIL $label: HTTP $code (expected $want)"; fail=1; return
  fi
  if [ "$want" = 200 ] && ! printf '%s' "$body" | python -c "import sys, json; d = json.load(sys.stdin); sys.exit(0 if ($cond) else 1)" 2>/dev/null; then
    echo "FAIL $label: the response content is not what was expected"; fail=1; return
  fi
  echo "ok   $label"
}

CHAMPION=011575986092c30523ecb71ff10cb473   # an RFM Champion
SAME_DAY=da122df9eeddfedc1dc1f5349a1a690c   # 2 orders on 1 purchase day
OUTSIDE=001ae44fa04911a9e9577356dce6c63c    # in customer_rfm, not in the segmentation snapshot

echo "--- customers ---"
check "customer list"              "/api/customers/?limit=2"                 200 "d['count']==94990 and len(d['results'])==2"
check "customers with 2+ orders"   "/api/customers/?min_orders=2&limit=1"    200 "d['count']==2888"
check "same-day customer"          "/api/customers/$SAME_DAY/"               200 "d['profile']['order_count']==2 and d['segmentation_inputs']['purchase_days']==1 and d['rfm']['segment']=='Lapsed high-value' and d['kmeans_status']=='available'"
check "champion"                   "/api/customers/$CHAMPION/"               200 "d['rfm']['segment']=='Champions' and d['rfm_status']=='available'"
check "customer outside snapshot"  "/api/customers/$OUTSIDE/"                200 "d['rfm_status']=='not_in_snapshot' and d['kmeans_status']=='not_in_snapshot' and d['segmentation_inputs'] is None"
check "unknown customer"           "/api/customers/00000000000000000000000000000000/" 404
check "malformed customer id"      "/api/customers/abc/"                     404
check "old ordering name rejected" "/api/customers/?ordering=frequency"      400

check "same-day customer predictions" "/api/customers/$SAME_DAY/" 200 "d['predictions_status']=='available' and d['predictions']['snapshot_date']=='2018-03-01' and d['predictions']['snapshot_in_training_data'] is True"

echo "--- segmentation ---"
check "RFM summary"                "/api/segmentation/rfm/summary/"          200 "d['customers_scored']==93358 and d['segments'][0]['segment']=='Champions' and d['segments'][0]['customers']==890"
check "RFM champions filter"       "/api/segmentation/rfm/?segment=Champions&limit=1" 200 "d['count']==890"
check "K-Means summary"            "/api/segmentation/kmeans/summary/"       200 "sorted(c['customers'] for c in d['clusters'])==[13431,21157,28602,30168]"
check "K-Means segment filter"     "/api/segmentation/kmeans/?segment=Poor%20delivery%20experience&limit=1" 200 "d['count']==13431"
check "K-Means bad segment"        "/api/segmentation/kmeans/?segment=Nonsense" 400
check "RFM limit 0"                "/api/segmentation/rfm/?limit=0"          400

echo "--- predictions ---"
check "logistic (reference)"       "/api/predictions/repeat-purchase/?limit=2" 200 "d['metadata']['snapshot_date']=='2018-03-01' and d['metadata']['customers_scored']==56630 and d['metadata']['snapshot_in_training_data'] is True and 0 < d['results'][0]['percentile'] <= 100"
check "lightgbm (challenger)"      "/api/predictions/challenger/?snapshot=2018-02-01&limit=1" 200 "d['count']==50273 and d['metadata']['model']['role']=='challenger'"
check "compare"                    "/api/predictions/compare/?limit=1"       200 "abs(d['metadata']['rank_correlation_spearman']-0.876)<0.01"
check "recorded model metrics"     "/api/predictions/models/"                200 "len(d['metrics'])==4"
check "unknown snapshot"           "/api/predictions/repeat-purchase/?snapshot=2018-09-01" 400
check "bad ordering"               "/api/predictions/compare/?ordering=score" 400

echo "--- CLV ---"
check "CLV summary"                "/api/clv/summary/"                       200 "d['overall']['customers']==5838 and d['tiers'][0]['customers']==584"
check "CLV single customer"        "/api/clv/?customer_id=12347"             200 "d['count']==1 and d['results'][0]['tier']=='Top 10%'"
check "CLV top tier filter"        "/api/clv/?tier=Top%2010%25&limit=1"      200 "d['count']==584"
check "CLV bad tier"               "/api/clv/?tier=Nonsense"                 400

echo "--- analytics ---"
check "analytics overview" "/api/analytics/overview/" 200 "all(d[k]['status']=='available' for k in ('olist','repeat_behaviour','segmentation','predictions','clv')) and d['olist']['data']['customers']==96096 and d['olist']['data']['delivered_orders']==96478 and abs(d['olist']['data']['delivered_revenue']-15422461.77)<0.01 and d['repeat_behaviour']['data']['with_2plus_purchase_days']==2149 and d['clv']['data']['separate_dataset'] is True"
check "revenue reconciles with RFM and K-Means value" "/api/analytics/overview/" 200 "abs(sum(s['total_value'] or 0 for s in d['segmentation']['data']['rfm']['segments'])-d['olist']['data']['delivered_revenue'])<0.5 and abs(sum(c['total_value'] for c in d['segmentation']['data']['kmeans']['clusters'])-d['olist']['data']['delivered_revenue'])<0.5"
check "customer insights" "/api/analytics/customer-insights/" 200 "[i['id'] for i in d['insights']]==['rfm_value_concentration','kmeans_value_concentration','delivery_and_reviews','repeat_buying','monthly_trend'] and all(i['status']=='available' for i in d['insights']) and abs([i for i in d['insights'] if i['id']=='delivery_and_reviews'][0]['data']['late']['avg_review_score']-2.57)<0.01"

echo "--- error format ---"
check "unknown API path" "/api/nothing-here/" 404
if [ "$(curl -s "$BASE/api/clv/?limit=0" | python -c "import sys, json; print(json.load(sys.stdin).get('code'))" 2>/dev/null)" = "validation_error" ]; then
  echo "ok   validation errors use the common error format"
else
  echo "FAIL validation errors do not use the common error format"; fail=1
fi

check "data sources" "/api/analytics/data-sources/" 200 "all(d[k]['status']=='available' for k in ('olist','clv','models','quality')) and [t['rows'] for t in d['olist']['data']['tables']]==[99441,94990,93358,310870] and d['olist']['data']['tables'][3]['snapshots']==10 and d['olist']['data']['customers']==96096 and len(d['quality']['data']['checks'])==6 and all(c['status']!='fail' for c in d['quality']['data']['checks']) and d['freshness']['status']=='available' and d['freshness']['data']['recorded'] is True and d['freshness']['data']['matches_current_data'] is True and isinstance(d['freshness']['data']['recorded_at'], str) and 'marts' not in str(d) and 'staging' not in str(d)"

check "RFM sorted by spend" "/api/segmentation/rfm/?segment=Lapsed%20high-value&ordering=-monetary&limit=5" 200 "d['count']==21087 and len(d['results'])==5 and all(a['monetary']>=b['monetary'] for a,b in zip(d['results'],d['results'][1:]))"
check "RFM sorted by recency" "/api/segmentation/rfm/?segment=At-risk%20customers&ordering=recency_days&limit=5" 200 "d['count']==565 and len(d['results'])==5 and all(a['recency_days']<=b['recency_days'] for a,b in zip(d['results'],d['results'][1:]))"
check "RFM old ordering name rejected" "/api/segmentation/rfm/?ordering=frequency" 400
check "retention summary" "/api/analytics/retention-summary/" 200 "d['rfm']['snapshot_date']=='2018-09-01' and d['scores']['snapshot_date']=='2018-03-01' and [s['segment'] for s in d['segments']]==['Champions','Loyal customers','At-risk customers','Potential loyalists','New customers','Lapsed high-value','Low-value or inactive'] and [s['segment'] for s in d['segments'] if s['needs_attention']]==['At-risk customers','Lapsed high-value'] and sum(s['customers'] for s in d['segments'])==d['coverage']['segmented_customers']==93358 and sum(s['customers_with_scores'] for s in d['segments'])==d['coverage']['with_scores'] and [s['customers'] for s in d['segments'] if s['segment']=='At-risk customers']==[565] and d['scores']['snapshot_in_training_data'] is True and 'marts' not in str(d) and 'staging' not in str(d)"

echo "--- CSV exports ---"
check_csv() {  # check_csv LABEL URL EXPECTED_DATA_ROWS HEADER_START
  local label="$1" url="$2" rows="$3" header="$4" code lines first count
  code=$(curl -s --max-time 120 -D /tmp/csv_headers.txt -o /tmp/csv_body.csv -w '%{http_code}' "$BASE$url")
  if [ "$code" != 200 ]; then echo "FAIL $label: HTTP $code"; fail=1; return; fi
  lines=$(wc -l < /tmp/csv_body.csv)
  first=$(head -n 1 /tmp/csv_body.csv | tr -d '\r')
  count=$(grep -i '^x-export-row-count:' /tmp/csv_headers.txt | tr -d '\r' | awk '{print $2}')
  if [ "$lines" != "$((rows + 1))" ] || [ "$count" != "$rows" ] || [[ "$first" != "$header"* ]] \
     || ! grep -qi '^content-type: text/csv' /tmp/csv_headers.txt \
     || ! grep -qi '^content-disposition: attachment' /tmp/csv_headers.txt; then
    echo "FAIL $label: lines=$lines count=$count header='$first'"; fail=1; return
  fi
  echo "ok   $label"
}
check "export index" "/api/analytics/exports/" 200 "len(d['exports'])==7 and d['max_rows']>0 and all(e['columns'] and e['notes'] for e in d['exports']) and 'marts' not in str(d) and 'staging' not in str(d)"
check_csv "export: customers with 2+ orders" "/api/analytics/exports/customers.csv?min_orders=2" 2888 "customer_unique_id,first_order_date,last_order_date,order_count,total_spent_brl"
check_csv "export: RFM Champions" "/api/analytics/exports/rfm-segments.csv?segment=Champions" 890 "customer_unique_id,segment,r_score"
check_csv "export: K-Means cluster" "/api/analytics/exports/kmeans-clusters.csv?segment=Poor%20delivery%20experience" 13431 "customer_unique_id,cluster,segment"
check_csv "export: repeat-purchase scores" "/api/analytics/exports/repeat-purchase.csv" 56630 "customer_unique_id,score,percentile"
check_csv "export: CLV top tier" "/api/analytics/exports/clv.csv?tier=Top%2010%25" 584 "customer_id,tier,clv_6m_gbp,clv_12m_gbp"
check "export with a bad filter" "/api/analytics/exports/clv.csv?tier=Nonsense" 400
check "unknown export" "/api/analytics/exports/nothing.csv" 404

check "cohort retention" "/api/analytics/cohorts/" 200 "d['last_complete_month']=='2018-08' and len(d['cohorts'])>=20 and all(m['active_pct'] is not None and 0<=m['active_pct']<=100 for c in d['cohorts'] for m in c['months']) and all(a['returned_by_customers']<=b['returned_by_customers'] for c in d['cohorts'] for a,b in zip(c['months'],c['months'][1:])) and all(m['returned_by_customers']<=c['customers'] for c in d['cohorts'] for m in c['months']) and 0<d['totals']['returned_in_a_later_month']<=2149 and 'marts' not in str(d) and 'staging' not in str(d)"

echo "--- scoring new rows ---"
check_post() {  # check_post LABEL URL BODY WANT_STATUS [CONDITION]
  local label="$1" url="$2" body="$3" want="$4" cond="${5:-True}" out code resp
  out=$(curl -s --max-time 120 -X POST -H 'Content-Type: application/json' -d "$body" -w $'\n%{http_code}' "$BASE$url")
  code="${out##*$'\n'}"
  resp="${out%$'\n'*}"
  if [ "$code" != "$want" ]; then echo "FAIL $label: HTTP $code (expected $want)"; fail=1; return; fi
  if [ "$want" = 200 ] && ! printf '%s' "$resp" | python -c "import sys, json; d = json.load(sys.stdin); sys.exit(0 if ($cond) else 1)" 2>/dev/null; then
    echo "FAIL $label: the response content is not what was expected"; fail=1; return
  fi
  echo "ok   $label"
}
check "prediction input schema" "/api/predictions/input-schema/" 200 "len(d['features'])==17 and len(d['example_row'])==17 and [m['key'] for m in d['models']]==['logistic','lightgbm'] and d['limits']['max_rows']>0 and d['reference']['snapshot_date']=='2018-03-01' and 'marts' not in str(d) and 'pit_features' not in str(d)"
SCORE_BODY=$(curl -s "$BASE/api/predictions/input-schema/" | python -c "import sys, json; d = json.load(sys.stdin); print(json.dumps({'model': 'both', 'rows': [{'id': 'smoke', 'features': d['example_row']}]}))")
check_post "score an example row" "/api/predictions/score/" "$SCORE_BODY" 200 "d['count']==1 and d['results'][0]['id']=='smoke' and all(0<=d['results'][0][m]['score']<=1 and 0<=d['results'][0][m]['percentile']<=100 for m in ('logistic','lightgbm')) and d['reference']['snapshot_in_training_data'] is True"
check_post "scoring rejects a negative value" "/api/predictions/score/" '{"rows":[{"features":{"order_days":-1}}]}' 400
check_post "scoring rejects an empty request" "/api/predictions/score/" '{"rows":[]}' 400

echo "--- CORS ---"
if curl -si -H "Origin: https://demo.lovable.app" "$BASE/api/customers/?limit=1" | grep -qi '^access-control-allow-origin: https://demo.lovable.app'; then
  echo "ok   CORS allows the Lovable origin"
else
  echo "FAIL CORS: the Lovable origin was not allowed"; fail=1
fi

echo
if [ "$fail" = 0 ]; then
  echo "ALL CHECKS PASSED"
else
  echo "SOME CHECKS FAILED. Last lines of the server log:"; tail -30 "$LOG"
fi
exit "$fail"
