# Medicaid

PolicyEngine determines Medicaid eligibility and enrollment for each person and assigns each enrollee an annual dollar value, `medicaid`. The valuation combines **policy-invariant trait cost groups** (`medicaid_cost_group`), **MACPAC FY 2023 state full-benefit per-enrollee anchors**, **institutional/HCBS LTSS and non-LTSS Medicare dual wraparound benchmarks**, **unwinding-bridged CMS NHE medical-cost uprating**, a **within-cell normalized SLCSP relative cost index** (`medicaid_slcsp_relative_cost_index`), and a **modeled Third-Party Liability (TPL) secondary-payer adjustment** (grounded in federal TPL rules) for enrollees who concurrently hold employer-sponsored insurance (`has_esi`).

## Eligibility and enrollment

`medicaid_category` (`policyengine_us/variables/gov/hhs/medicaid/eligibility/categories/medicaid_category.py`) assigns each person the first coverage category they meet, in this order:

1. SSI recipient
2. Infant, young child or older child
3. Pregnant
4. Parent or caretaker relative
5. Young adult (ages 19-20)
6. Adult (the ACA expansion group)
7. Optional senior or disabled
8. Medically needy
9. Working disabled Buy-In
10. Section 1115 minimum essential coverage adult
11. Healthier Mississippi Waiver

42 CFR 435.119(b)(4) excludes people otherwise eligible for and enrolled in mandatory coverage, and 42 CFR 435.119(b)(3) excludes individuals entitled to or enrolled in Medicare (`is_medicare_eligible`). The model prioritizes mandatory categories before the adult expansion group. An adult's own employer-sponsored insurance (`has_esi`) does not bar enrollment in the ACA adult group (42 CFR 435.119(b) sets no private-insurance exclusion), while for a parent or caretaker relative of dependent children living with them and below the applicable state age limit (under 19 by federal default, under 21 in New Jersey and the other states that `child_coverage/age_limit.yaml` sets at 21, per 42 CFR 435.119(c)), a dependent child's qualifying coverage (including `has_esi`) can satisfy the separate child-coverage requirement (`meets_medicaid_adult_group_child_coverage_requirement`) and affect the caretaker's adult-group eligibility. Concurrent employer coverage also affects Medicaid valuation through the third-party liability rules described below.

`is_medicaid_eligible` (`policyengine_us/variables/gov/hhs/medicaid/eligibility/is_medicaid_eligible.py`) requires a category and an eligible immigration status. Where federal or Arkansas work requirements apply, it also requires the person to meet them. It also counts people eligible for California's Former Foster Youth Program (`ca_ffyp_eligible`), Illinois's Health Benefits for Immigrants (`il_hbi_eligible`) and Rhode Island's state-funded postpartum coverage (`ri_medicaid_state_funded_postpartum_eligible`).

`medicaid_enrolled` marks an eligible person as enrolled when `takes_up_medicaid_if_eligible` is true, subject to covered months, Rhode Island postpartum CHIP enrollment and the exclusion for Marketplace coverage with advance premium tax credit payments. `takes_up_medicaid_if_eligible` is a data-seeded input that defaults to true, so household calculations enroll every eligible person unless overridden; in population runs, the microdata supply it.

### Working disabled Buy-In

The annual Buy-In category records eligibility in at least one month. Use `medicaid_category_monthly` for individual months. The Medicare Savings Program cost calculation excludes only the months covered by full Medicaid. A worker who no longer meets buy-in requirements can qualify through a medically needy budget in the remaining months. Declining an available buy-in does not itself establish spenddown eligibility. Supply a specific monthly category for other changes, including `NONE` for a gap. Annual take-up, cost group and Marketplace eligibility still use annual information. An eligible worker taking up Medicaid purchases each eligible Buy-In month by default. Use the monthly `takes_up_medicaid_buy_in` input to exclude declined or unpurchased months and set it back to true when coverage starts. An ordinary Medicaid category takes priority. A quoted state premium can be positive even if the person declines the offer. The household pays only for purchased months in the selected Buy-In category.

Texas uses separate earnings budgets for [eligibility](https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111) and the [premium](https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-117). For example, a worker with $4,500 monthly wages, no other income or special exclusions and $800 mandatory payroll deductions has $2,207.50 countable for eligibility and $3,700 for the earned premium. The March 2026 quote is $40. Enter the full mandatory amount in `tx_mbi_mandatory_payroll_deductions` when known. The default estimates employee FICA only.

[New York](https://www.health.ny.gov/health_care/medicaid/program/buy_in/) uses separate work and financial tests, including rules for medically improved workers. New York currently collects no premium. The [proposed demonstration amendment](https://www.medicaid.gov/medicaid/section-1115-demo/demonstration-and-waiver-list/82656) remains pending.

The [federal employment authorities](https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work) allow states to set different financial tests. The shared monthly screen covers 42 state programs in addition to the five program-specific calculations for California, Illinois, Mississippi, New York and Texas. Alabama, the District of Columbia, Oklahoma and Tennessee have no general full-coverage worker buy-in identified in the 2026 comparison. Help paying Medicare premiums is separate.

- Enter actual compensation in `medicaid_worker_buy_in_earnings` and hours in `medicaid_worker_buy_in_hours` when the annual average is unsuitable. Paid work and reported disability stand for verified work and medical findings. A disability finding can hold despite earnings above substantial gainful activity.
- In Arizona, Montana and Utah, report `medicaid_worker_buy_in_working` when actual work and the first or last paycheck fall in different months. Use `medicaid_worker_buy_in_medically_improved` only for an agency-confirmed determination with the required prior coverage. Arizona, Connecticut and North Carolina test an earnings equivalent. Kansas, Missouri, Nebraska, Ohio, Pennsylvania and Washington test hours and wages. Washington uses the statewide wage as a proxy. Supply eligibility directly for a higher local wage.
- Report `medicaid_worker_buy_in_work_extension` only for approved months in Kansas, Maryland, Minnesota, Nevada, North Carolina, Ohio, Rhode Island and Washington. The model cannot determine the reason for leave, remaining months or compliance from a missing paycheck. Supply a verified quote if the agency freezes a previous premium. For Kansas, report the final birthday month of an enrollee turning 65.
- The shared rules use SSI exclusions where applicable. Supply `medicaid_worker_buy_in_countable_income` and `medicaid_worker_buy_in_resources` for unusual allocations, trusts, approved accounts and state-specific exclusions. Gross and unearned income caps still apply separately. Couple calculations rely on established co-resident spouses. Household calculations approximate dependent membership using the modeled family.
- The Buy-In category includes the adult [MassHealth CommonHealth program](https://www.mass.gov/info-details/masshealth-commonhealth). The [adult waiver](https://www.mass.gov/doc/eligibility-operations-memo-23-28-updated-changes-to-streamline-masshealth-commonhealth-eligibility-for-adults-0/download#page=1) covers qualifying disabled people ages 19 through 64 without an hours test. [Seniors](https://www.mass.gov/doc/eligibility-operations-memo-23-19-updated-changes-to-masshealth-commonhealth-eligibility-for-seniors-0/download#page=1) can meet the work test or supply their consecutive enrollment history in `ma_commonhealth_consecutive_years`.
- Florida requires reported developmental disability and qualifying waiver enrollment. Virginia requires a WIN account. New Jersey requires a prior disability determination for people entering at 65 or older. Pennsylvania Workers with Job Success requires enrollment history. These facts cannot be inferred from wages.
- `medicaid_worker_buy_in_premium` gives the regular quote and `medicaid_worker_buy_in_fee` gives an initial or annual charge for the shared programs. Monthly billing requires both eligibility and take-up. In Missouri report dental and optical costs separately from other insurance. The January–March Missouri interior premium bands are estimates based on the statutory percentages and the prior poverty guideline. Report enrollment or renewal months and verified exemptions separately. Supply the individual state determination directly for special health insurance credits, hardship or tribal exemptions, cost caps, unusual family budgets or payment grace periods.
- Pennsylvania's basic and medically improved groups require income below 250% of poverty. Workers with Job Success requires income above 250% and below 600%. Idaho charges 7.5% of the excess above 250%, including when the result is under $10.
- North Carolina's [statute](https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_108A/GS_108A-66.1.html) includes 200% and 450% of poverty. Use the first positive premium at 200% and the full rate at 450%, with the agency bands in between. The [agency chart](https://policies.ncdhhs.gov/wp-content/uploads/MA-2180-HCWD-ADA-Approval.pdf#page=9) places equality in the lower bands. The quote projects the monthly net budget over a year and limits equal monthly payments to 7.5% through 450%, rounding the limit down to cents. A separate [federal rule](https://www.law.cornell.edu/uscode/text/42/1396o#g) requires the full premium above an indexed annual individual AGI threshold. Supply the verified premium directly for irregular income, state subsidies or a different agency determination.
- The schedules are 2026 estimates. A schedule researched for part of the year may be backfilled before its effective date. The state source notes identify unresolved administrative criteria. No prior-year or future-year verification is implied.

### Massachusetts CommonHealth children and premium assistance

[MassHealth CommonHealth](https://www.mass.gov/doc/130-cmr-505000-masshealth-coverage-types-5/download#page=11) covers children through age 18 with a disability determination who cannot get MassHealth Standard. Working 18-year-olds can qualify despite substantial gainful activity. Report a verified finding of nonqualified residence under color of law in `ma_commonhealth_child_nonqualified_prucol`. Enter the state’s eligibility determination directly when an unmodeled Standard entitlement or failure to use required insurance changes eligibility.

[Table 3 of the demonstration](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ma-masshealth-wftc-overlay-09252026.pdf#page=49) also recognizes uninsured children eligible for CHIP. The model keeps those children in CHIP and uses the `MA_COMMONHEALTH_CHILD` Medicaid category for otherwise uncovered children. Enter insurance held at application. Eligibility uses the annual child screen. Premiums begin after `ma_commonhealth_child_approval_month`, which defaults to ongoing coverage.

The [2026 premium schedule](https://www.mass.gov/doc/eom-25-18-increase-in-premium-billing-amounts-for-2026-and-future-annual-premium-billing-amount-changes-beginning-in-2027-0/download#page=2) uses the modeled family for child premium billing. The lowest child income percentage sets the tier through 300% of poverty. A child at or below 150% waives every child’s charge. Higher-income children use the adult schedule. When CommonHealth children and ordinary CHIP children share a tax unit, the model charges the higher bill. Supply actual amounts if the agency groups members differently.

Report each member’s approved monthly `ma_commonhealth_premium_assistance` once. [MassHealth](https://www.mass.gov/info-details/masshealth-premium-assistance-pa) verifies insurance and cost effectiveness. The award offsets the full premium down to zero. Without assistance, report qualifying private coverage using `ma_medicaid_worker_supplemental_premium` for adults and children above 300% of poverty. Use `ma_commonhealth_child_premium_exempt` for each affected child when a parent pays for a subsidized qualified health plan or the child qualifies for another [verified exemption](https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=11).

### Family medically needy coverage

The [federal budget rule](https://www.law.cornell.edu/cfr/text/42/435.831) permits different family income methods and budgets up to six months. The model uses a separate family pathway in 33 jurisdictions. The annual SSI budget remains a separate test for covered aged, blind or disabled applicants.

| Initial community budget | Jurisdictions |
|---|---|
| One month | CA, DC, FL, GA, HI, IL, MI, MT, ND, NE, TN, TX, UT |
| Two months | IA |
| Three months | AR, KY, LA |
| Six months | CT, KS, MD, ME, NC, NJ, PA, RI, VA, VT, WI, WV |
| One or six months | MN, NH |
| Three or six months | WA |
| Outpatient month and six-month full coverage | NY |

Supply the initial month with `medicaid_family_medically_needy_budget_start_month` for the shared state budgets. Unspecified budgets begin in January. The default uses the shorter budget where there is a choice. Use `medicaid_family_medically_needy_elect_six_months` for the other election. Bills accumulate only inside the assigned budget. A verified cash payment can supplement bills in Kansas, Minnesota for one-month budgets, Montana, Utah and Washington. Iowa covers the entire qualifying certification period. Flag each retroactive Arkansas month so that months preceding categorical eligibility are removed from the budget. Report full-time work for Tennessee student earners. Minnesota uses secondary school enrollment at 18 as a proxy for graduation by 19. Flag only the one to three requested retroactive months for Kentucky. For Wisconsin report an employer-coverage denial when it is the only reason a child fails ordinary BadgerCare Plus.

Report the state unit size, monthly countable income and resources in `medicaid_family_medically_needy_budget_size`, `medicaid_family_medically_needy_income` and `medicaid_family_medically_needy_resources` when default units or exclusions differ. The calculations approximate historical cash-assistance units with current household links and apply routine earnings allowances. For dependent care, temporary work incentives and special support disregards use verified additional deductions. For Virginia and Michigan supply the existing Medicaid locality or shelter area. Vermont and Louisiana use the reported county. Family standards beyond a printed table use its last row unless an increment is specified.

[New York](https://www.health.ny.gov/health_care/medicaid/excess_income.htm) distinguishes one month of outpatient coverage from the six-month test for inpatient care. Use `ny_medicaid_excess_income_budget_months` at the start of an elected period. Enter eligible paid and unpaid credits, district deposits and later settlements once each. Determine billing and entitlement separately using `ny_medicaid_excess_income_amount_due`, `ny_medicaid_family_medically_needy_full_coverage` and `ny_medicaid_excess_income_refund_or_credit`. The ledger uses the current and preceding calendar years. Costs still use the selected category's average monthly value, including outpatient-only months.

Kansas uses family Medicaid MAGI without an asset test for children and pregnant applicants. Arkansas changes its large-family table in August. In Montana the family work disregard requires passing the gross household test. Use verified countable income for units above the eight published sizes. The medical expense option uses one living allowance per household. The [rule](https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.82.1107) covers families and the [approved plan](https://www.medicaid.gov/medicaid/spa/downloads/MT-22-0002.pdf#page=15) uses the same adjustment for each group. The model uses the [published 2026 amount](https://dphhs.mt.gov/assets/hcsd/fmamanual/CMA002.pdf#page=1) of $391. The state labels it for aged, blind and disabled applicants. The latest annual adjustments match published amounts, though compounding from the 2022 base alone gives a lower result. A cash payment cannot be combined with that allowance.

The [MassHealth demonstration](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ma-masshealth-wftc-overlay-09252026.pdf#page=42) and current community eligibility rules distinguish disability and institutional pathways. The model does not grant a general community family deductible in Massachusetts. The [2026 financial rules](https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=7) reserve the former one-time CommonHealth deductible section.

New York applies the agency's full dependent-care limits to part-time employment and deducts up to $100 of current support per household. Louisiana's [eligibility manual](https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/H-1000.pdf#page=1) directs staff to Z-300. That chart sets urban amounts for East Baton Rouge, Jefferson, Orleans and St. Bernard and rural amounts for every other parish. The proposed interpretations and alternative readings are recorded in the source conflict register.

[Florida](https://www.myflfamilies.com/documents/Family-Related%20Medicaid%20Program%20Fact%20Sheet%20%28October%202025%29.pdf#page=5) covers qualifying pregnant applicants, children and caretakers. Its monthly budget uses the applicant's Medicaid household MAGI and the family income standard without another five-point disregard. [Texas](https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1350-calculating-household-income) screens ordinary Medicaid and CHIP first, covers children and pregnant applicants, and applies its own family budget, disregard and child resource test. Current income defaults to annual amounts spread evenly across months. Supply `medicaid_household_income_monthly` for Florida or `tx_medicaid_family_medically_needy_income` for Texas when current amounts differ.

#### Medically needy students

From 2026, states listed in `student_states.yaml` include qualifying 18-year-olds in the medically needy child group. Report full-time secondary school or equivalent vocational or technical training with `is_full_time_student` and `is_in_secondary_school`. Full-time K–12 enrollment also qualifies. The model assumes timely completion unless `medicaid_medically_needy_student_expected_to_finish_before_19` is false. A qualifying student’s family budget includes the resources of responsible parents.

[Kentucky](https://apps.legislature.ky.gov/law/kar/titles/907/020/001/) excludes students serving in the armed forces. Set `ky_medicaid_medically_needy_student_is_independent` for students who support themselves or who became emancipated by marriage and have not returned to a parent’s or another relative’s home. Kentucky’s retroactive budget rules still apply.

[Utah](https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm) uses the educational program’s definition of full-time attendance. The [family budget](https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/404-5_Whose_Income_to_Count_for_Family_Related_Medically_Needy_Medicaid.htm) includes countable parental income for a qualifying student living with their parents. Utah tests spenddown monthly.

[West Virginia](https://www.medicaid.gov/medicaid/spa/downloads/WV-25-0003.pdf#page=83) covers qualifying students separately from its general group for children under 18. [Section 3.3.1.B](https://bfa.wv.gov/media/40020/download?inline#page=334) includes summer breaks. The program must be expected to end before the student turns 19, but the graduation ceremony may take place later.

#### Medical bills and months of coverage

Enter `medicaid_family_medically_needy_expenses` separately for each applicant and budget month. Include only usable bills after third-party payments and previous use. A shared bill may count toward more than one applicant's budget if the state permits. Unspecified months get zero. For example, a two-person Florida family with $6,000 monthly countable income must meet a $5,613 share in that month. The model does not infer verified bills or service dates from annual medical spending.

A qualifying month counts once, including partial coverage. The model carries coverage established in pregnancy to year end. Use `medicaid_family_medically_needy_pregnancy_continuation` for verified months protected across years. Outside the New York ledger there is no automatic cross-year spillover. Annual category priority cannot represent all switches among pathways.

[CMS minimum essential coverage designations](https://www.medicaid.gov/medicaid/eligibility-policy/minimum-essential-coverage) distinguish directly eligible applicants from those who need spenddown. A family spenddown alone does not block Marketplace credits. The annual comparison uses any direct month of comprehensive benefits. Review other coverage separately.

## Value per enrollee

Three variables carry the value:

- `medicaid` adds `medicaid_cost`.
- `medicaid_cost` is zero for people who do not enroll. For an enrollee the model multiplies `medicaid_cost_if_enrolled` by `medicaid_coverage_months_if_enrolled` divided by 12. This uses an even monthly cost approximation. Categories with annual eligibility retain a full year of costs.
- `medicaid_cost_if_enrolled` (`policyengine_us/variables/gov/hhs/medicaid/costs/medicaid_cost_if_enrolled.py`) computes the annual value for person $i$ in state $s$ in year $t$:

$$
\text{medicaid\_cost\_if\_enrolled}_i(t) = B_{s, \text{cell}(i)}(t) \times r_i \times m_{\text{payer}}(i, t)
$$

where:

- $B_{s, \text{cell}(i)}(t)$ is the state-by-valuation-cell per-enrollee anchor in year $t$ (`calibration.gov.hhs.medicaid.per_enrollee`);
- $r_i$ is the within-cell relative SLCSP cost index (`medicaid_slcsp_relative_cost_index`);
- $m_{\text{payer}}(i, t)$ is the employer-sponsored insurance third-party liability secondary-payer multiplier (`calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier`).

### Policy-invariant trait cost groups (`medicaid_cost_group`)

To prevent reforms that shift already-enrolled individuals between legal eligibility categories (for example, `ADULT` to `SSI_RECIPIENT`) from creating phantom spending jumps, `medicaid_cost_group` (`policyengine_us/variables/gov/hhs/medicaid/costs/medicaid_cost_group.py`) classifies every person strictly from demographic, disability, co-resident caretaker, and LTSS receipt/facility traits — reading **zero policy parameters** anywhere in its dependency graph. Groups are assigned in the following precedence order:

1. `LTSS`: actual institutional LTSS users (any month of `is_in_medicaid_facility`, or `receives_medicaid_long_term_care_services` without any HCBS setting).
2. `HCBS_LTSS`: actual non-institutional HCBS LTSS users (`receives_medicaid_long_term_care_services` with any month of `medicaid_ltss_setting == HCBS` and no Medicaid facility stay; `medicaid_ltss_setting` alone selects a financial screen and never establishes service receipt).
3. `AGED`: individuals age 65 and older (non-LTSS).
4. `DISABLED`: disabled or blind individuals under age 65 (`is_disabled`, `is_blind`, or `meets_ssi_disability_criteria`, evaluated before the SSI substantial gainful activity screen).
5. `CHILD`: non-disabled individuals under age 19.
6. `ADULT_PARENT_OR_PREGNANT`: pregnant adults, parents (`is_parent`), or co-resident demographic adult caretakers of a minor under age 19 in the same tax unit and household who has no co-resident linked parent.
7. `ADULT_OTHER`: all other non-disabled adults ages 19 to 64.

### State per-enrollee anchors, LTSS, and non-LTSS Medicare dual wraparound

Parameters under `policyengine_us/parameters/calibration/gov/hhs/medicaid/per_enrollee/` anchor $B_{s, \text{cell}(i)}(t)$ to primary administrative data:

- **MACPAC FY 2023 state and national full-benefit FYE tables** (`child.yaml`, `other_adult.yaml`, `new_adult.yaml`, `disabled.yaml`, `aged.yaml`, `total.yaml`, and `national/*.yaml`): transcribed from MACPAC MACStats (February 2026), Exhibit 22. Non-expansion states and suppressed cells store `0` and fall back to the state-price-adjusted national anchor `national_group * (state_total / national_total)`, preventing divide-by-zero errors on Medicaid expansion reforms.
- **Non-institutional community adjustments** (`disabled_non_institutional_factor.yaml = 0.89`, `aged_non_institutional_factor.yaml = 0.52`): derived from the MedPAC–MACPAC Data Book (December 2025), Exhibits 16 and 17, removing institutional LTSS service shares (`11%` disabled, `48%` aged) while deliberately retaining community HCBS outlays in the mixed community anchor for the civilian non-institutionalized survey frame (which lacks LTSS receipt flags).
- **Institutional and HCBS LTSS benchmarks** (`institutional_ltss.yaml = $61,030`, `hcbs_ltss.yaml = $53,526` in FY 2023 national dollars): derived from MACStats (February 2026), Exhibit 20, scaled to each state by `state_total / national_total`.
- **Non-LTSS Medicare dual wraparound (`MEDICARE_DUAL_NON_LTSS`):** Under 42 U.S.C. 1396a(a)(25), Medicaid pays secondary to Medicare. For any non-LTSS enrollee with `medicare_enrolled == True` (regardless of `medicaid_cost_group`, including `AGED`, `DISABLED`, or an SSDI Medicare enrollee without a disability trait flag), `medicaid_cost_if_enrolled` replaces the primary-payer anchor with the sum of national Medicare premium buy-in (`medicare_dual_non_ltss.medicare_premiums = $1,839` FY 2023, MACStats Exhibit 19) plus state-scaled non-LTSS acute wraparound and Medicare cost sharing (`medicare_dual_non_ltss.acute_wraparound = $4,459.26` CY 2022, MedPAC–MACPAC Data Book Exhibits 18 and 29).

### Unwinding-bridged CMS NHE medical-cost uprating

`extend_medicaid_per_enrollee` (`policyengine_us/parameters/uprating_extensions.py`) projects all dollar anchors under `calibration.gov.hhs.medicaid.per_enrollee` across **2013–2100** using CMS National Health Expenditure Projections 2025–2034 (Tables 1 and 17):

- **2013–2025 (unwinding bridge):** uses overall per-capita national health spending growth (`calibration.gov.hhs.cms.nhe_per_capita`, CMS NHE Table 1), avoiding double-counting the 2023–2025 post-PHE unwinding composition jump in aggregate Medicaid spending per enrollee.
- **2026–2034:** uses projected Medicaid spending per enrollee growth (`calibration.gov.hhs.cms.medicaid_spending_per_enrollee`, CMS NHE Table 17).
- **2035–2100:** glides linearly to the 2026 Medicare Trustees' long-range per-capita health spending growth path (`4.3%` in 2050, `4.1%` in 2100).

| Valuation cell | National FY 2023 | National 2024 | National 2026 | National 2031 |
|---|---:|---:|---:|---:|
| `CHILD` | $4,056.98 | $4,305.74 | $4,823.30 | $5,978.06 |
| `ADULT_PARENT_OR_PREGNANT` | $6,816.81 | $7,234.80 | $8,104.44 | $10,044.75 |
| `ADULT_OTHER` | $8,098.65 | $8,595.23 | $9,628.41 | $11,933.57 |
| `MEDICARE_DUAL_NON_LTSS` | $6,588.51 | $6,992.49 | $7,833.01 | $9,708.34 |
| `AGED` (non-Medicare) | $13,771.68 | $14,616.12 | $16,373.01 | $20,292.93 |
| `DISABLED` (non-Medicare) | $27,087.73 | $28,748.66 | $32,204.33 | $39,914.47 |
| `HCBS_LTSS` | $53,526.00 | $56,808.05 | $63,636.53 | $78,871.94 |
| `LTSS` (institutional) | $61,030.00 | $64,772.17 | $72,557.96 | $89,929.28 |

*Values shown are household-mode anchors ($r_i = 1.0$, `has_esi = False`). `MEDICARE_DUAL_NON_LTSS` is a secondary-payer Medicare wraparound benchmark; all other rows are primary-payer Medicaid anchors.*

### Employer-sponsored insurance (ESI) third-party liability (TPL) secondary-payer pricing

Under federal third-party liability law, Medicaid is the payer of last resort behind private employer-sponsored group health plans:

- **42 U.S.C. 1396a(a)(25)** requires state Medicaid agencies to ascertain and pursue the legal liability of third parties, explicitly including ERISA group health plans (`29 U.S.C. 1167(1)`).
- **42 CFR 433.139(b)(1)** mandates cost avoidance when probable third-party liability is established and caps Medicaid's secondary payment to the extent that its allowed payment schedule exceeds the third party's payment. Statutory pay-and-chase exceptions apply under **42 CFR 433.139(b)(3)**: (i) for preventive pediatric services including EPSDT (**42 U.S.C. 1396a(a)(25)(E)(i)**, **42 CFR 433.139(b)(3)(i)**), states pay first and seek reimbursement where expected recovery exceeds its cost (**42 U.S.C. 1396a(a)(25)(B)**), except that a state may condition payment on the liable third party failing to pay within 90 days after the provider initially submits the claim to that third party if doing so is cost-effective and will not adversely affect access to care; and (ii) for claims where third-party liability derives from an absent parent whose support obligation is enforced by the State Title IV-D agency (**42 U.S.C. 1396a(a)(25)(F)(i)**, **42 CFR 433.139(b)(3)(ii)**), payment is conditioned on the liable third party failing to pay within 100 days after the provider initially submits the claim to that third party (with payment permitted within 30 days after that submission if cost-effective and necessary to ensure access to care), with the state required to seek reimbursement where expected recovery exceeds its cost (**42 U.S.C. 1396a(a)(25)(B)**).
- **42 U.S.C. 1396e** authorizes states to enroll beneficiaries in cost-effective group health plans (Health Insurance Premium Payment / HIPP), paying enrollee premiums and excess cost sharing while treating the group health plan as a liable third party under Section 1396a(a)(25).

Public administrative tables (CMS NHE, MACStats) do not publish a direct national Medicaid-as-secondary-payer spending share for concurrent-ESI enrollees. `medicaid_cost_if_enrolled` uses a **calibrated modeling assumption** via `calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier` (default **`0.22`** from `2013-01-01`), informed by large-employer plans covering ~85%–86% of in-network commercial expenses (Peterson-KFF Health System Tracker, leaving ~14%–15% in enrollee cost sharing on a commercial-expense denominator), 42 CFR 433.139(b)(1)'s lesser-of cap on commercial-covered claims, and Medicaid-only wraparound services (such as dental, vision, non-emergency medical transportation, EPSDT for children, and specialty behavioral health) plus occasional HIPP premiums:

$$
m_{\text{payer}}(i, t) = \begin{cases}
\text{esi\_cost\_multiplier}(t) & \text{if } \texttt{has\_esi}_i \land \neg\texttt{is\_any\_ltss}_i \land \neg\texttt{medicare\_enrolled}_i \\
1.0 & \text{otherwise}
\end{cases}
$$

Two coverage groups are explicitly excluded from the ESI multiplier:

1. **Identified institutional and HCBS LTSS enrollees (`LTSS` and `HCBS_LTSS`):** Private commercial ESI generally does not cover custodial nursing-facility care or Medicaid HCBS long-term services and supports, so identified LTSS/HCBS recipients remain at `1.0x` even when `has_esi` is true. *(For unflagged community `AGED` and `DISABLED` non-Medicare enrollees whose anchors retain embedded community HCBS when LTSS receipt/setting inputs are absent, `esi_cost_multiplier` scales the full mixed community anchor.)*
2. **Medicare-Medicaid dual enrollees (`medicare_enrolled == True`):** Non-LTSS Medicare duals are already valued at secondary-payer acute wraparound (`MEDICARE_DUAL_NON_LTSS`), so applying `esi_cost_multiplier` would improperly double-discount their wraparound cost.

Because `has_esi` defaults to `False`, enrollees without employer coverage are unaffected. Analysts can override `calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier` via a reform (for example, `0.50` for reduced-form crowd-out sensitivity or `1.0` for legacy primary-payer parity) without modifying code.

| 2026 household-mode value ($r_i = 1.0$) | California | New Jersey | New York | Texas |
|---|---:|---:|---:|---:|
| `CHILD`, `has_esi = False` | $4,395.45 | $4,996.99 | $5,229.33 | $5,110.69 |
| `CHILD`, `has_esi = True` (`0.22x`) | $967.00 | $1,099.34 | $1,150.45 | $1,124.35 |
| `ADULT_OTHER`, `has_esi = False` | $8,322.23 | $8,617.43 | $9,375.96 | $8,497.03 |
| `ADULT_OTHER`, `has_esi = True` (`0.22x`) | $1,830.89 | $1,895.84 | $2,062.71 | $1,869.35 |
| `DISABLED` (non-Medicare), `has_esi = False` | $37,979.46 | $40,936.15 | $44,206.83 | $31,694.66 |
| `DISABLED` (non-Medicare), `has_esi = True` (`0.22x`) | $8,355.48 | $9,005.95 | $9,725.50 | $6,972.83 |
| `MEDICARE_DUAL_NON_LTSS` (any `has_esi`) | $7,361.51 | $8,273.04 | $9,474.48 | $7,169.51 |
| `LTSS` institutional (any `has_esi`) | $66,499.34 | $78,212.19 | $93,650.43 | $64,032.11 |

### Within-cell relative SLCSP cost index (`medicaid_slcsp_relative_cost_index`)

`medicaid_slcsp_cost_index` reads the January SLCSP premium for the household's rating area, normalized to an enrollee aged 0 (`slcsp_age_0`). The [ACA page](aca.md) describes rating areas, age curves, and family tiers:

- In every state except New York and Vermont, `medicaid_slcsp_cost_index` equals `slcsp_age_0 * slcsp_age_curve_multiplier`. Alabama, DC, Massachusetts, Minnesota, Mississippi, Oregon and Utah use their own curves, and the other 42 states use the federal default curve (which from 2018 assigns an enrollee aged 64 or older 3.92 times the index of a child under 15 in the same rating area).
- New York and Vermont rate premiums by family tier (`medicaid_slcsp_family_tier_category`):

| Tier | New York factor | Vermont factor |
|------|----------------:|---------------:|
| One adult | 1.00 | 1.00 |
| Two adults | 2.00 | 2.00 |
| One adult with one or more children | 1.70 | 1.93 |
| Two adults with one or more children | 2.85 | 2.81 |
| Children only | 0.412 | Age-rated |

`medicaid_slcsp_family_tier_multiplier` multiplies a New York tier factor by 1.05 when one of the tax unit's enrollees is a tax dependent aged 26 to 29 (backfilled from 2023-01-01 to 2015) and adds the one-adult factor for each enrolled adult beyond two. `medicaid_slcsp_family_tier_person_share` multiplies the age-0 premium by the factor and splits the result evenly among the tax unit's enrollees. `is_medicaid_slcsp_dependent_child` counts as a child anyone aged 20 or younger, a tax dependent under 26, and (in New York) a tax dependent aged 26 to 29. A Vermont child-only tax unit receives the age-rated index (`slcsp_age_0`).

`medicaid_slcsp_relative_cost_index` (`policyengine_us/variables/gov/hhs/medicaid/costs/medicaid_slcsp_relative_cost_index.py`) turns raw `medicaid_slcsp_cost_index` into $r_i$ in two modes:

- **Household calculations (`is_over_dataset = False`):** In unreformed calculations with formula-computed inputs, `medicaid_slcsp_relative_cost_index` returns `1.0` for every person. Holding a person's valuation traits fixed (`medicaid_cost_group`, `medicare_enrolled`, `has_esi`, `state_code`), adding unrelated household members or separate households never changes `medicaid_cost_if_enrolled`, which equals $B_{s, \text{cell}(i)}(t) \times m_{\text{payer}}(i, t)$ (adding a co-resident unlinked minor to an adult's tax unit and household can change that adult's demographic `medicaid_cost_group` from `ADULT_OTHER` to `ADULT_PARENT_OR_PREGNANT`). If a caller or reform supplies an explicit `medicaid_slcsp_relative_cost_index` input or overrides `calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier` (when `esi_secondary_applies` is true), `medicaid_cost_if_enrolled` scales linearly with those supplied or overridden values; overriding other `calibration.gov.hhs.medicaid.per_enrollee` parameters can change state-ratio denominators (`national.total`) or trigger state-to-national fallback branches (`state_val > 0`).
- **Population runs (`is_over_dataset = True`):** In dataset baseline mode, $r_i$ equals raw `medicaid_slcsp_cost_index` divided by the baseline enrollment-weighted mean of positive-index enrollees in the same `(state, valuation cell)` (where valuation cell is `MEDICARE_DUAL_NON_LTSS` for non-LTSS Medicare duals and `medicaid_cost_group` otherwise), with `1.0` assigned whenever a person's raw index is 0 or the baseline cell has no positive-index enrollees. Because zero-index enrollees are excluded from the cell mean and receive `1.0`, the enrollment-weighted mean of $r_i$ in every non-empty cell is identically `1.0`. On reform branches (both constructor reforms and `get_branch(..., clone_system=True)` clones), `medicaid_slcsp_relative_cost_index` returns the frozen baseline array so eligibility reforms never drift existing enrollees' relative indices (including NY/VT family-tier shares). `has_esi` is intentionally kept outside the cell partition so thin `(state, cell, has_esi)` microdata denominators are avoided and precomputing/storing `medicaid_slcsp_relative_cost_index` keeps `medicaid_cost_if_enrolled` strictly household-local and linear in weights for chunked and reweighted microsimulations (see [chunked calculations](../../usage/chunked-calculations.md)).

### Federal and state shares

`medicaid_federal_cost` multiplies `medicaid_cost` by `medicaid_federal_share`, and `medicaid_state_cost` takes `medicaid_cost * (1 - medicaid_federal_share)`. Because `medicaid_cost` already reflects trait-group anchors and secondary-payer TPL multipliers, both federal and state outlays scale proportionately. `medicaid_federal_share` applies the ACA expansion FMAP (`gov.hhs.medicaid.cost_share.expansion_fmap`, 42 U.S.C. 1396d(y)) to the federally matched adult expansion category and the state's regular FMAP (`gov.hhs.medicaid.cost_share.fmap`, 42 U.S.C. 1396d(b)) to other federally matched categories, returning `0` for people without a federally matched category or qualifying federal immigration status (42 U.S.C. 1396b(v), 8 U.S.C. 1611 and 1613), including state-only coverage such as California's state-funded Medi-Cal, Illinois Health Benefits for Immigrants, and Rhode Island state-funded postpartum coverage outside a Title XIX category.

### Net income

`household_health_benefits` lists `medicaid_cost`, so Medicaid counts toward `household_benefits` and net income only when `gov.simulation.include_health_benefits_in_net_income` is true (default `False`).

## Legacy state-total and eligibility-group files

Several legacy variables and parameter files remain in the package for backward compatibility and state-specific programs, though `medicaid_cost_if_enrolled` no longer reads them:

- `medicaid_slcsp_state_denominator`, `medicaid_slcsp_cost_index_filled`, `medicaid_slcsp_state_average_cost_index`, and `calibration.gov.hhs.medicaid.totals.{spending,enrollment}`: retained for backward compatibility and aggregate benchmarking. Under the historical $S_s \times c_i / D_s$ calculation, an unreformed one-person household with formula-computed inputs and positive state enrollment evaluated to $S_s / E_s$ (in multi-person households, other members' positive indices also entered `medicaid_slcsp_state_average_cost_index` even when only one person was enrolled), whereas reforms that retained the baseline denominator while changing the cost index scaled linearly with the reform index instead.
- `medicaid_group` and the legacy FY 2022–2023 `spending/by_eligibility_group/` and `enrollment/` files: no federal Medicaid cost formula reads `medicaid_group`, while Oregon's `or_healthier_oregon_cost_if_enrolled` and Washington's `wa_apple_health_cost_if_enrolled` continue to read those state group files.

## Known limits

- **Unmodeled survey-frame dual LTSS and embedded community HCBS:** Default CPS microdata lack LTSS service-receipt indicators, so community Medicare duals without explicit LTSS receipt or facility flags receive the non-LTSS acute wraparound benchmark (`MEDICARE_DUAL_NON_LTSS`) rather than blending clinical-level-of-care HCBS outlays (`HCBS_LTSS` and `LTSS` apply directly when receipt or facility stay is supplied). Unmodeled dual LTSS is tracked separately in macro reconciliation. Conversely, unflagged non-Medicare `AGED` and `DISABLED` community anchors retain embedded community HCBS outlays, so applying `esi_cost_multiplier` to unflagged enrollees in those cells discounts the full mixed anchor.
- **Calibrated ESI multiplier, static `has_esi`, and annual survey timing:** `esi_cost_multiplier = 0.22` is a calibrated modeling assumption rather than a directly tabulated CMS secondary-payer share. In addition, `policyengine-us` holds `has_esi` fixed at its input value across eligibility reforms (not modeling ESI crowd-out endogenously), and in default survey microdata `has_esi` is an annual boolean derived from interview-time/survey-reported ESI coverage that is applied to the full year's Medicaid valuation whenever true. Analysts scoring large eligibility expansions can override `calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier` to test sensitivity.
- **Unconditional Exhibit 22 baseline anchors:** MACPAC Exhibit 22 per-enrollee anchors are unconditional averages across all full-benefit FYE enrollees in each state and group (already including enrollees with concurrent private coverage). Within affected non-LTSS, non-Medicare cells, applying `esi_cost_multiplier` reduces prior modeled baseline spending assigned to `has_esi = True` enrollees by `(1 - esi_cost_multiplier)` (`78%` at the default `0.22`), so the dataset-level baseline reduction equals `78%` of the weight-and-index-weighted spending of `has_esi = True` enrollees in those cells (not directly determined by an unweighted coverage headcount), while `has_esi = False` household values retain the existing modeled anchors (incorporating community non-institutional factors, state-to-national fallback where applicable, and CMS NHE uprating).
- **Age-64 SLCSP curve cap:** No ACA SLCSP age curve rises after age 64, so within-cell relative SLCSP weights do not increase with age beyond 64.
- **Population-average dual Medicare premium buy-in:** `medicare_dual_non_ltss.medicare_premiums` uses MACStats Exhibit 19's population-average aged Medicare premium payment rather than individualized Part A/B buy-in for rare enrollees with `medicare_quarters_of_coverage < 40`.

## References

1. MACPAC. [MACStats: Medicaid and CHIP Data Book (February 2026), Exhibits 14, 19, 20, 21, and 22](https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=64).
2. MedPAC and MACPAC. [Data Book: Beneficiaries Dually Eligible for Medicare and Medicaid (December 2025), Exhibits 16, 17, 18, 28, and 29](https://www.macpac.gov/wp-content/uploads/2026/10/Dec25_MedPAC_MACPAC_DualsDataBook-WEB508-FINAL.pdf#page=38).
3. CMS. [National Health Expenditure Projections 2025–2034, Tables 1 and 17](https://www.cms.gov/files/zip/nhe-projections-tables.zip).
4. 42 U.S.C. 1396a(a)(25). [State plans for medical assistance — third-party liability](https://www.law.cornell.edu/uscode/text/42/1396a#a_25).
5. 42 CFR 433.139. [Payment of claims — third-party liability cost avoidance and pay-and-chase exceptions](https://www.ecfr.gov/current/title-42/section-433.139#p-433.139(b)(1)).
6. 42 U.S.C. 1396e. [Enrollment of individuals under group health plans (HIPP)](https://www.law.cornell.edu/uscode/text/42/1396e).
7. MACPAC. [Third party liability](https://www.macpac.gov/subtopic/third-party-liability/).
8. MACPAC. [Federal Requirements and State Options: Premium Assistance (September 2018)](https://www.macpac.gov/wp-content/uploads/2017/11/Federal-Requirements-and-State-Options-Premium-Assistance.pdf#page=1).
9. Peterson-KFF Health System Tracker. [Tracking the rise in premium contributions and cost-sharing for families with large employer coverage](https://www.healthsystemtracker.org/brief/tracking-the-rise-in-premium-contributions-and-cost-sharing-for-families-with-large-employer-coverage/).
10. 42 CFR 435.119. [Coverage for individuals age 19 or older and under age 65 at or below 133 percent FPL](https://www.ecfr.gov/current/title-42/section-435.119).
11. 42 U.S.C. 1396d. [Definitions (FMAP and expansion FMAP)](https://www.law.cornell.edu/uscode/text/42/1396d).

### Ordinary child Medicaid decisions

Report a confirmed infant, young child or older child determination for its exact months in `medicaid_category_monthly`. These decisions can establish annual eligibility even if the annual income test fails. The model counts the covered months once and leaves unreported months to their usual tests. Providing an annual category still establishes a full-year default. Immigration and take-up rules continue to apply.

[Oregon](https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135) protects ordinary child Medicaid through the sixth birthday month or 24 months, whichever ends later. Enter `or_medicaid_child_certification_month` in the year of the approved request or the month after the renewal due date. Use a completed determination with no outstanding verification. For the birthday year, enter `or_medicaid_child_sixth_birthday_month`. The model also recognizes explicitly reported prior-year Oregon residence, ordinary child category and enrollment together as continuing coverage through the sixth birthday month. It assumes no interruption unless reported and does not start a new 24-month period from annual enrollment.

Report the first month after an early closure in `or_medicaid_child_termination_month` for death, leaving the state, voluntary termination or an agency finding of erroneous approval. Income changes do not end protection. Use monthly category decisions for multiple periods in one year, unresolved verifications, assumed newborn eligibility and changes to a different program.

Oregon continues protection for a previously enrolled [Medicaid expansion CHIP child](https://www.medicaid.gov/medicaid/spa/downloads/OR-24-0006.pdf#page=11) on the same terms. Protected months take priority over a worker offer or spenddown. A reported monthly category records a different agency decision.

For the annual ACA minimum essential coverage indicator, a covered child buy-in month counts even when the annual Medicaid category is medically needy. A confirmed [Iowa MKSN](https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16) award can run concurrently with spenddown. A favorable screening alone in a spenddown month does not establish a separate award.

### Medicaid buy-ins for children with disabilities

Starting in 2026, the model checks five [Family Opportunity Act](https://www.law.cornell.edu/uscode/text/42/1396a#cc) groups after existing Medicaid routes. A child needs an SSI disability finding but does not have to receive SSI, work or pass an SSI resource test. Enter the employer's share of an available family plan in `medicaid_child_buy_in_employer_share` and report enrollment in `medicaid_child_buy_in_insured`. Report these facts in each applicable month. A missing month assumes no employer offer or private coverage. An offer covering at least half of premiums requires participation.

| State | Monthly budget and premium |
| --- | --- |
| [Colorado](https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100) | Section 8.100.6.Q limits income after disregards to 300% of poverty and directs employed 16–18-year-olds to the worker program. The default uses SSI countable income as a proxy before age 18. Supply the state budget at 18 and for different allocations or exclusions. Family premiums range from $0 to $120. |
| [Iowa](https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16) | Rule 75.6(7) sets a 300% limit for Medicaid for Kids with Special Needs. Supply the net non-MAGI budget after exemptions, work deductions and diversions. Report relatives on other full Medicaid cases. There is no separate MKSN premium in the rule. |
| [Louisiana](https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303) | Gross SSI-source family income is limited to 300%. The calculation excludes linked stepparents and stepsiblings. Other creditable insurance reduces family premiums above 200%. |
| [North Dakota](https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35) | Supply net family income under section 75-02-02.1-39 for the 250% test. The premium uses 5% of gross countable family income less approved insurance credits. |
| [Texas](https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-6300-eligibility-income-budgeting) | The model applies the ineligible sibling allowance, subtracts $85 and tests half the remainder against 150% of poverty. [Premiums](https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7400-premium-amounts) use the budget before the final exclusion, family size and employer insurance with or without state premium assistance. |

Use monthly `medicaid_child_buy_in_family_size`, `medicaid_child_buy_in_income` (final countable amount) and `medicaid_child_buy_in_gross_income` for agency budgets. Missing required net budgets do not establish eligibility. Without parent links the model assumes a nuclear family. Iowa includes the applicant’s linked spouse and the children of either spouse once. Report different family units for siblings in training, North Dakota caretaker relatives, or other special arrangements. Supply monthly ages and `medicaid_child_buy_in_turns_19` for the birthday month in North Dakota and Texas.

The monthly financial and nonfinancial screen is separate from [continuous eligibility](https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=4). Enter the initial approval month in `medicaid_child_buy_in_determination_month` for billing. Enter `medicaid_child_buy_in_effective_month` for an approved renewal or when regular coverage starts in a different month. Otherwise the approval month sets the start. For example, a July 2025 award protects January through June 2026. A July 2026 renewal protects the next twelve months. Report both years’ states after an interstate move. The previous state’s award does not transfer. The annual count includes child coverage outside spenddown months and counts overlapping months once. Declining a worker offer preserves an approved child award while its protection lasts. Without a reported award the model uses the monthly screen. In Colorado, an eligible working teenager can return to the child route in a month without worker coverage.

Report the first uncovered month in `medicaid_child_buy_in_termination_month` for death, leaving the state, voluntary termination or an agency finding of erroneous eligibility. The age limit applies separately. Income changes alone cannot end a protected period. Use `medicaid_child_buy_in_active` for retroactive coverage or multiple starts in one year. The model does not infer termination from unpaid bills.

Texas counts siblings through the month they turn 18 or, with verified school or training attendance, 22. Supply consecutive monthly ages and `medicaid_child_buy_in_sibling_attendance` for the sibling. Use the same nonzero parent identifier for siblings with a common parent living elsewhere.

Colorado, Louisiana and Texas use the modeled family for one monthly bill, even across tax returns. [Texas N-7200](https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7200-premiums-multiple-mbic-eligible-families) charges the lowest participating quote, including zero. The first participating recipient with the selected quote carries the bill on their tax return. Paid premiums exclude uncovered months. Report agency waivers, cost-sharing room remaining, insurance offsets and actual monthly bills when they differ from the schedule, including Texas retroactive premiums. The model does not track arrears or annual caps across months.

### Louisiana Act 421 Children's Medicaid Option

[Louisiana's Act 421-CMO](https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331) provides state-plan Medicaid to eligible children receiving care at home. The annual screen starts in the model in 2026. A Louisiana resident must be under 19, a citizen or qualified noncitizen, and disabled under the SSI definition. Enter the child's own verified monthly income and countable resources at assessment in `la_act_421_cmo_monthly_income` and `la_act_421_cmo_resources`. For 2026 the [special income limit](https://www.medicaid.gov/medicaid/spa/downloads/LA-23-0002.pdf#page=34) is three times the individual SSI benefit, or $2,982 per month. The individual [SSI resource limit](https://www.law.cornell.edu/cfr/text/20/416.1205) is $2,000. Both limits are inclusive. Enter zero explicitly when applicable. Parents' finances are excluded.

Report `la_act_421_cmo_level_of_care_met` for a current assessment of hospital, nursing facility or ICF/IID level of care. Report the separate findings for safe home care and lower annual cost than comparable institutional care in `la_act_421_cmo_safe_at_home` and `la_act_421_cmo_cost_effective`. Missing findings or budgets do not establish eligibility. The annual category follows ordinary Medicaid and precedes spenddown and premium routes. Supply monthly categories or coverage decisions for partial-year cases. This pathway establishes Medicaid coverage without separately awarding or pricing long-term care services.
