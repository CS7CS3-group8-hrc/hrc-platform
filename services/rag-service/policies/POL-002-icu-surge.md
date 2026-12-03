# POL-002 ICU surge escalation (SAMPLE)

Sample policy written for the thin slice. It is not a real hospital policy.

1. When a hospital's ICU occupancy is above 90% for more than 30 minutes, the ICU Management Agent raises
   a surge alert to the regional layer.
2. During a surge, the Allocation Coordinator stops recommending new ICU admissions to that hospital and
   ranks the other hospitals by free ICU beds and travel time.
3. Elective surgery that needs an ICU bed after the operation is reviewed by the ICU consultant, who decides
   whether it goes ahead.
4. The surge ends when occupancy has stayed below 85% for 60 minutes.
