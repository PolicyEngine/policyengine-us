# Pell Grant

## Award years

Model year `Y` represents the award year from July 1 of `Y` through June 30 of the following year. January 1 parameter dates label the model year. For example, model year 2017 uses the [2017–2018 award limits](https://fsapartners.ed.gov/knowledge-center/library/dear-colleague-letters/2016-10-18/gen-16-19-subject-2017-2018-federal-pell-grant-payment-and-disbursement-schedules).

## Expected family contribution (EFC)

For model years 2015–2023 the model uses each year's regular minimum and maximum Scheduled Awards and EFC eligibility limit. It uses the full nine-month EFC and full-time, full-year attendance costs. From 2024 it uses the Student Aid Index (SAI).

The [2022–2023 EFC Formula Guide, pp. 7 and 9–10](https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7) calls for whole-dollar results at each worksheet step. The model rounds half dollars up. Before applying any rate it rounds the income, allowances, assets or adjusted available income that the rate multiplies. For Formulas A, B and C it rounds the head's asset contribution before adding it to available income, rounds the total contribution before dividing by the number in college, and rounds the resulting share when calculating EFC.

The number in college depends on the formula. Formula A counts the dependents in college, or one when there are none, and leaves out the parents ([20 U.S.C. § 1087oo(b)(3) (2018)](https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partF-sec1087oo.htm)). Formula B counts the student and a spouse in college ([§ 1087pp(a)(2)](https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partF-sec1087pp.htm)). Formula C counts the student, a spouse in college and the dependents in college ([§ 1087qq(a)(3)](https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partF-sec1087qq.htm)). Formulas B and C always count the student being assessed. Both college enrollment inputs count because part-time enrollment means at least half time. A spouse on the same return or in the same marital unit counts once.

Formula A uses the dependent student's income protection allowance for each award year, from $6,310 in 2015–16 to $7,600 in 2023–24. Negative student assets count as zero.

For Formula A, the model floors the parent share and the student's income contribution at zero. It rounds the student's income and asset contributions separately before adding them. A directly supplied combined student contribution rounds as one amount. A directly supplied EFC replaces the calculation and rounds as one amount for both eligibility and award size. Core stores inputs in single precision. Amounts in whole cents still round correctly below $262,144. From there, an amount ending in 49 cents can round up. For example, $262,144.49 is stored as $262,144.50. Reforms use the same variables.

## Full-time award and limits

Under [34 CFR § 690.62](https://www.govinfo.gov/content/pkg/CFR-2022-title34-vol4/pdf/CFR-2022-title34-vol4-sec690-62.pdf#page=1), the annual award starts with the [full-time payment schedule](https://fsapartners.ed.gov/sites/default/files/2023-01/2023-24PaymentSchedule.pdf#page=4). Drop cents from costs and round the nine-month EFC half up, with a floor of zero. An EFC above the year's ceiling gives no grant.

Costs at or above the maximum count as the maximum. Below it, rows run from $100k through $100k + $99 for integer k starting at zero, ending just below the maximum. Use the whole-dollar floor of (low + high + 1) / 2. Zero EFC has its own column. Positive columns run from $100k + $1 through $100k + $100, ending at the EFC ceiling. Subtract the whole-dollar floor of (low + high) / 2 for that column from the row amount.

[20 U.S.C. § 1070a(b)(3)–(4) (2018)](https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partA-subpart1-sec1070a.htm) limits the annual award to cost less EFC. For example, in 2023–24 the $767 cell at $7,395 cost and $6,656 EFC leaves only $739, below the $750 published minimum. The model retains that minimum even where the remaining cost reaches the statute's ten percent ($739.50) but falls short of $750. The gap between thresholds is at most $40.50 across these years. Multiply a qualifying award by months in school divided by nine, then limit it to both the remaining cost and the annual maximum, with a floor of zero.

## Remaining limitations

Before 2024, primary income and head allowances are inputs. On separate returns, enter the couple's combined income on both returns as described in `pell_grant_primary_income`. Dependents on the spouse's separate return are omitted. The simplified formula retains its $50,000 income limit. That formula and the automatic zero need a listed benefit or a return of the filers without [Schedule 1](https://fsapartners.ed.gov/sites/default/files/2022-08/2324EFCFormulaGuide.pdf#page=4). The model takes business, farm, rental, partnership, estate, alimony, refund, gambling and other income as a sign of that schedule. It doesn't look for adjustments such as a health savings account deduction, for a dislocated worker, or at a spouse's separate return. The model omits part-time disbursement schedules, the 2015–16 eligible career pathway schedule and additional year-round awards above the annual maximum.
