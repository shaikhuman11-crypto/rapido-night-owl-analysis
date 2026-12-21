CFO Decision Memo: Zippto Night Owl Pilot (23:00–03:59 IST)

## 1. Executive Recommendation: Conditional Rollback & Targeted Restructuring
*Do NOT scale Night Owl (00:00–03:59 IST) broadly in its current form.* Post-launch midnight orders (00:00–03:59 IST) generated *-₹308,434.43* in net contribution margin (and *-₹183,848.73* across the extended 23:00–03:59 IST window). While late-evening orders (23:00–23:59 IST) remain contribution-positive, post-midnight orders lose money on every basket due to peak rider payouts, fixed store overhead, SLA degradation, and promo dilution.

*Recommended Action Plan:*
1. *Keep 23:00–23:59 IST active across all stores:* Captures profitable late-evening demand without triggering the ₹2,300/night post-midnight store fixed cost.
2. *Restrict 00:00–03:59 IST to high-density flagship hubs (e.g., Bengaluru):* Bengaluru nearly breaks even (-₹3.17 CM/order), whereas Gurugram (-₹50.65 CM/order) and Hyderabad (-₹32.22 CM/order) incur heavy per-order losses.
3. *Replace blanket free_delivery at night with a Minimum Order Value (MOV ≥ ₹299):* In the A/B experiment, free_delivery reduced contribution margin per order from *₹83.10 (Control)* to *₹74.27 (Treatment)*—a -₹8.83 margin erosion per order.

---

## 2. Three Core Evidence Pillars from the Data
1. *Unit Economics Compression (00:00–03:59 IST vs Daytime):*
   - *High Rider Payouts:* Average rider cost jumps from *₹34.51/order* during the day to *₹58.00/order* between 00:00–03:59 IST (+68% increase).
   - *Negative Net Margin:* Post-launch 00:00–03:59 IST recorded *4,063 orders* and *₹1,234,091.62* in net revenue, but resulted in *-₹308,434.43* net contribution margin after deducting ₹58/order rider payouts, ₹7/order packaging, and ₹2,300/night store operating costs.
2. *Operational SLA Degradation at Night:*
   - On-time delivery compliance drops from *85.56% during the day* to *68.32% between 00:00–03:59 IST, risking customer churn and higher refund exposure (overall refunds totaled **10,085 rows / ₹3,374,853.45 GMV*).
3. *A/B Experiment Margin Dilution (free_delivery vs control):*
   - Post-launch free_delivery orders earned *₹74.27 CM/order* compared to *₹83.10 CM/order* in control, proving that waiving delivery fees hurts unit profitability when rider payouts are fixed at ₹58/order.

---

## 3. Data Hygiene, Methodology & AI Audit Notes
- *Data Cleaning Pipeline:* Out of raw orders.csv, we converted *182,234 UTC timestamps* to Asia/Kolkata (IST), removed *9,485 duplicate rows* and *937 test orders (is_test == True), standardized city spelling variants (Bengaluru, Mumbai, Gurugram, Hyderabad), and isolated **10,085 refund rows, yielding **316,981 clean delivered orders*.
- *AI Error Caught & Fixed:* Initial city-name normalization grouped Bengaluru, Mumbai, and Gurugram but missed Hyd vs Hyderabad spelling variants in Q5; auditing the query output caught the split and unified all four cities.
- *Key Risks & Next Steps:* Closing post-midnight operations in low-density zones may slightly reduce daytime order frequency among night-active users; monitor 4-week cohort retention alongside MOV pricing tests.