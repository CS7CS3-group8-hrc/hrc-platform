# POL-001 Inter-hospital patient transfer (SAMPLE)

Sample policy written for the thin slice. It is not a real hospital policy.

1. A transfer to another hospital is only recommended when the receiving hospital has reported a free
   bed of the right type (ward, ICU or high dependency) in the last 15 minutes.
2. Every transfer recommendation made by an agent must be approved by the sending hospital's bed manager
   before any message is sent to the receiving hospital.
3. The receiving hospital's bed manager has 10 minutes to accept or decline. With no answer, the
   recommendation moves to the next best hospital.
4. Patient details are only shared over the direct link between the two hospitals, never through the
   regional layer.
