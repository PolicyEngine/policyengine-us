Correct Hawaii CCAP under chapter 17-798.3 from September 2021. The three fixes promised by January 15, 2027 change these 2026 annual payments for registered family care at $600 a month.

- When a child in care names two resident parents and only one parent is marked true, count all three. With the listed parent earning $3,200 a month, $3,744 falls to $0 if the second parent is idle or works ten hours a week for $1,600 a month.
- An inactive disabled parent's own linked parent cannot supply the second parent's activity. At $3,000 a month the payment falls from $5,760 to $0. If pay is solely for past work, set hi_ccap_activity_eligible to false.
- A listed dependent in full-time study with no family head or spouse keeps 30 hours of care despite a ten-hour job. At $400 a month the payment rises from $4,008 to $7,200.

A lone false works like a blank list. For a ten-hour aunt beside the $3,200 parent, list the parent and child as true and the aunt as false to receive $4,512 instead of $1,320. A sibling outside care can still identify a parent or account for a child count. Only the possible second-parent check ignores the sibling's blank slot when another child receives care. Naming the idle filer changes $5,664 to $0.
