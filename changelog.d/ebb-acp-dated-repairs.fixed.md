Use each household's own annual net broadband cost and qualifying month for EBB and ACP. For households already eligible, use college inputs to model pre-2024 Pell eligibility and assume K–12 attendance at ages 5–17 when finding the first qualifying month. Another household's meal approval no longer grants automatic January coverage to an unapproved schoolchild, while preserving a household's own school-meal eligibility and start month. A blank May 2024 discount keeps the applicable ceiling even when another household reports a discount. Spread annual net costs over the remaining months when the only monthly bills entered are zeros.

Identical entries can still describe different families. For Tribal households with December SNAP, earlier results sometimes matched the correct annual amount only because another household supplied the missing entry.

- With January enrollment, 2021 EBB can fall from the correct $600 to $75 and 2022–2023 ACP from $900 to $75. Outside Tribal lands the same omission lowers 2021 EBB from $400 to $50 and 2022-2023 ACP from $360 to $30. Enter ebb_first_month=1 or acp_first_month=1.
- An unreported 2023 Pell Grant can reduce ACP from the correct $900 to $75. Supply pell_grant or the college facts that establish eligibility.
- A migratory child outside school can raise 2023 ACP from the correct $75 to $900. Enter is_in_k12_school=false.
- For a child with independent meal approval, or a child in a Community Eligibility Provision school, 2022 or 2023 ACP can fall from the correct $900 to $75 on Tribal lands or from $360 to $30 elsewhere, if approval is left blank beside another household's approval. Enter is_approved_for_free_or_reduced_price_school_meals=true.

If the provider passed through nothing in May 2024, a blank beside another household's May discount can raise annual ACP from the correct $300 to $335 on Tribal lands or from $120 to $134 elsewhere. Enter acp_may_2024_discount=0.

For the January 15, 2027 repairs, annual totals still cannot show when prices changed. Supply broadband_cost and monthly gross bills in fcc_monthly_broadband_cost.

- Beside another household's net cost, $1,440 gross on Tribal lands without Lifeline, billed only in January–April, previously gave $0. In 2021 EBB now pays $600 although all bills preceded launch. In 2022 or 2023 ACP now pays $900 although four $360 bills qualify for only $300. In 2024 a $471 non-Tribal gross line with all net charges after May can rise from the correct $0 to $134.
- With $144 net cost, phone_cost of $480 ($111 Lifeline) and July–December zero monthly bills, 2024 non-Tribal ACP now pays $110. Previously it paid $134 alone or $120 beside another household's May discount. Equal January–June charges warrant $110, but charges of $30, $30, $30, $30, $23 and $1 warrant $134.

Monthly bills alone can also leave 2025 Lifeline at $0 instead of $111 for twelve $50 bills. Enter broadband_cost=600.

Three combinations of entries affect households with a gross bill or a blank meal approval.

- Beside a net bill and zero TANF or SNAP, a household first receiving SNAP in December 2022 now gets $75 on Tribal lands or $30 elsewhere instead of $0. With only the zero benefit entered next door, the same correction reduces $900 to $75 or $360 to $30.
- Beside reported meal approval and household meal category, January and July TANF give $360 of 2023 ACP outside Tribal lands. April and July TANF give $270 instead of $360.
- Beside a net bill, first SNAP in February 2024 with no May discount can raise ACP from $0 to $300 on Tribal lands or $120 elsewhere. Enrollment by February 7 warrants $225 or $90. First qualification after February 7 warrants $0. Enter is_acp_eligible for every household to flag those excluded by the cutoff.

Annual EBB and ACP eligibility still can miss a family's only qualifying Pell Grant or school meal approval when another household supplies Pell, attendance or meal approval information. Entries for TANF, Head Start, SNAP, SSI or WIC can still obscure another household's benefit timing.
