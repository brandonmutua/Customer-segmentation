# Customer lifetime value: Online Retail II

**Data.** 2009-12-01 to 2011-12-09; sheet overlap removed, rows without customer ID dropped, cancellations netted against the orders they cancel,
non-product codes dropped. 5,838 customers scored.

**Method.** BG/NBD expected purchases x spend (own average order value; first-purchase-based estimate for customers with no repeat). Validated on a 180-day holdout.

**Holdout results (4,942 customers).**
```
            predicted_total  actual_total  total_error_%    MAE  spearman  top10%_capture_%
BG/NBD             7526.540        7660.0         -1.742  1.035     0.624            43.577
naive rate         7931.984        7660.0          3.551  1.070     0.577            42.507
```

```
                                predicted_total  actual_total  total_error_%      MAE  spearman  top10%_capture_%
naive rate x own avg                3777496.156    4238031.01        -10.867  542.563     0.589            62.834
BG/NBD x own avg                    3534274.023    4238031.01        -16.606  545.925     0.610            63.369
BG/NBD x spend rule (selected)      3499507.155    4238031.01        -17.426  539.467     0.626            63.297
```

Top 10 holdout customers hold 20.6% of holdout revenue; revenue error is -17.4% with them and -10.4% without.
Order value for the same customers changed +8.3% between calibration and holdout.
