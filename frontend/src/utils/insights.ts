import type { Insight, InsightAvailable, InsightUnavailable, MonthlyTrendData } from '../types/analytics'

/** The monthly_trend insight, or undefined if the response does not contain it. */
export function findMonthlyTrend(
  insights: Insight[],
): InsightAvailable<MonthlyTrendData> | InsightUnavailable | undefined {
  const found = insights.find((insight) => insight.id === 'monthly_trend')
  return found as InsightAvailable<MonthlyTrendData> | InsightUnavailable | undefined
}
