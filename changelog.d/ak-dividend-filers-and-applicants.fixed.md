Added Alaska examples and tests for spouses aged 18 and 17 or 17 and 16.
Complete HEAD and SPOUSE roles and joint filing put $38,000 of wages and
two $1,200 payments on the younger couple's return as $40,400 of AGI.
A separate return for the 25-year-old with $5,400 of income avoids $75 of
dependent tax and lowers the parents' premium tax credit income by $5,400.
Age and income alone do not reassign roles or returns.

Documented and tested `takes_up_ak_permanent_fund_dividend_if_eligible: false`
for nonapplicants. It removes $1,702 in 2024 and $1,200 in 2026 from gross
income. Overriding only the regular dividend leaves energy relief in place.
Filing and application examples do not change calculations for identical inputs.

In 2026, a baby born in the qualifying year with one named, ineligible
parent gains $1,200 when an eligible parent under 18 reports enough
remaining children to cover every other unlinked child under 18 in the
home, even those with two parent IDs. Two such babies gain $2,400.
If the count is ambiguous, the baby can miss $1,200 until the second
parent ID is entered. A nonapplicant can receive $1,200 in the model
until take-up is set to false. Supply the other parent ID when a parent
lives elsewhere. For allowable absences during study or service, record
Alaska residence under AS 43.23.008.
