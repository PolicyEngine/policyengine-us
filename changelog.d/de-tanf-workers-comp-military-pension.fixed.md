Delaware cash aid now counts a parent's workers' compensation, disability pay from a job and military pension as unearned income. For a parent with two children and $24,000 in workers' compensation, the 2026 grant falls from $4,257 to $0.

Pairing a parent and grown child on the same return no longer makes either a stepparent. An entered military pension total no longer hides another family's retired or survivor pay. If a grandfather reports only one child and that child is the grown parent, his pension is left out. An aunt can report that she is not a parent. Their 2026 grants stay at $5,127 and $3,402 respectively until the extra adult is marked outside the unit, giving the $4,257 and $2,532 due.

When children identify their parent in the assistance unit and do not name the stepparent, only the part of a stepparent's $15,000 military pension above the one-person need standard counts. The 2026 grant stays at $5,127, or $4,257 as due when the stepparent is marked outside the unit.

Four limits remain for follow-up on January 15, 2027. Amounts below are annual grants before the change, now and under the rule, in that order.

- A grandfather claims two unlinked grandchildren and reports no own-child count, even if the grown parent identifies him. With a $21,600 pension in 2026 the grants are $5,127 / $0 / $4,257. With $19,200 in 2027 they are $5,856 / $0 / $4,860. Link the children to their parent and set the grandfather's `de_tanf_is_assistance_unit_member` to false.
- An aunt claiming one child without relationship details receives $3,402 / $0 / $2,532 with $9,000 of compensation in 2026 and $3,888 / $0 / $2,892 with $9,600 in 2027. Enter `is_parent: false`, zero own children and assistance unit membership of false for her.
- Children on a joint return omit parent IDs or name the stepparent as a parent. The full $14,400 or $15,000 pension counts in 2026, giving $5,127 / $0 / $4,257. Outside the unit, a $24,000 pension can instead be missed, giving $4,257 / $4,257 / $0. Identify only the parent in the unit and mark the stepparent outside it.
- Compensation paid only in January is spread over the year. For $11,400 in 2026 the grants are $4,257 / $0 / $3,919. For $12,000 in 2027 they are $4,860 / $0 / $4,455. Enter `tanf_gross_unearned_income` for all twelve months, including zeroes.
