from policyengine_us.model_api import *


class medicaid_ltss_individual_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable income under an individual budget"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Computes each person's individual income budget independently of "
        "the assistance-unit election. Delaware applies the $20 general "
        "exclusion to non-needs-based unearned income first, then carries "
        "the unused exclusion to earnings before deducting $65 and "
        "qualifying impairment-related work expenses, then counting "
        "half the earnings remainder (DSSM 20200.2(f), 20240.1 and "
        "20240.3; 20 CFR 416.1112(c)(4)-(7)). "
        "Applicants with a community spouse receive only the eligible "
        "$20 exclusion (DSSM 20990). Washington removes representable "
        "WAC 182-513-1340 source exclusions before the SIL comparison "
        "and income budget. Texas uses income remaining outside the "
        "qualified income trust, excluding qualifying interest and dividends "
        "under MEPD E-3331.1 and E-3331.2. New Jersey evaluates gross income "
        "remaining outside a qualified income trust without N.J.A.C. "
        "10:71-5.3 exclusions (N.J.A.C. 10:71-5.6(d)1). Florida evaluates "
        "gross income remaining outside a qualified income trust after "
        "excluding interest and dividends on countable and federally "
        "excluded resources (Fla. Admin. Code Ann. R. 65A-1.713(2)(e); "
        "DCF ESS §1840.1000). Colorado evaluates gross income remaining "
        "outside a valid Income Trust without SSI exclusions, excluding "
        "long-term care insurance benefit receipts (10 CCR 2505-10 "
        "§ 8.100.7.A.1 and § 8.100.7.C.3). Ohio (Ohio Admin. Code "
        "5160:1-6-03.1(H)(1)) and Alabama (Ala. Admin. Code r. "
        "560-X-25-.10(3) and .16(2)(e)) evaluate gross income remaining "
        "outside a QIT without SSI disregards or investment exclusions, "
        "excluding Veterans Affairs Aid and Attendance payments reported in "
        "medicaid_ltss_va_aid_and_attendance_income (20 CFR 416.1103(b)(1)). "
        "Oregon evaluates gross income remaining outside a valid all-income "
        "Income Cap Trust after excluding bank-account and security interest "
        "and dividends (OAR 461-145-0030(4), 461-145-0108(1)(a), "
        "461-155-0250(2)) and VA Aid and Attendance payments (OAR "
        "461-145-0580). Under the federal statute-first rule (42 USC "
        "1396a(a)(10)(A)(ii)(V), 1396b(f)(4)(C), and 1396r-5(b)(2)), "
        "Georgia (GA DHS Medicaid Policy Manual §§ 2407, 2499, and 2510), "
        "Indiana (405 IAC 2-1.1-5(g) and 2-3-29), and Idaho (IDAPA "
        "16.03.05.720 and .872.02) evaluate gross income remaining outside "
        "a QIT without 42 USC 1382a(b) disregards, countable-resource "
        "interest/dividend exclusions above the 300% federal gross "
        "ceiling, or community-property income splitting, excluding "
        "non-income VA Aid and Attendance payments (20 CFR 416.1103(b)(1)). "
        "State-specific non-income exclusions such as reported SSI, "
        "qualifying German reparations, or exempt reduced $90 VA pensions "
        "in Indiana (Medicaid PM 2800/3400) are not modeled separately."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3300-sources-unearned-income",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-6",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0030",
        "https://www.oregon.gov/odhs/rules-policy/ssprules/ssp-31-2026.pdf#page=21",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0580",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=47",
    )

    def formula_2026_01_01(person, period, parameters):
        ssi_exclusions = parameters(period).gov.ssa.ssi.income.exclusions
        state = person.household("state_code", period)
        earned = person("medicaid_ltss_qit_adjusted_earned_income", period)
        unearned = person("medicaid_ltss_qit_adjusted_unearned_income", period)
        needs_based = person("medicaid_ltss_qit_adjusted_needs_based_income", period)
        unearned_disregard = min_(
            max_(unearned - needs_based, 0), ssi_exclusions.general
        )
        unused_general_disregard = max_(ssi_exclusions.general - unearned_disregard, 0)
        impairment_expenses = person(
            "medicaid_ltss_excluded_impairment_related_work_expenses", period
        )
        countable_earned = max_(
            earned
            - unused_general_disregard
            - ssi_exclusions.earned
            - impairment_expenses,
            0,
        ) * (1 - ssi_exclusions.earned_share)
        ordinary_budget = unearned - unearned_disregard + countable_earned
        gross = earned + unearned
        community_spouse_budget = gross - min_(
            max_(gross - needs_based, 0), ssi_exclusions.general
        )
        delaware_budget = where(
            person("medicaid_ltss_has_community_spouse", period),
            community_spouse_budget,
            ordinary_budget,
        )
        washington_excluded = person("wa_medicaid_ltss_excluded_income", period)
        texas_excluded = person(
            "tx_medicaid_ltss_excluded_interest_and_dividends", period
        )
        florida_excluded = person("fl_medicaid_ltss_excluded_income", period)
        colorado_excluded = person("co_medicaid_ltss_excluded_income", period)
        oregon_excluded = person("or_medicaid_ltss_excluded_income", period)
        states = state.possible_values
        va_aa_raw = max_(
            person("medicaid_ltss_va_aid_and_attendance_income", period), 0
        )
        va_aa_state = (
            (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
        )
        va_aa_excluded = where(
            va_aa_state,
            min_(
                va_aa_raw,
                max_(unearned - oregon_excluded, 0),
            ),
            0,
        )
        return where(
            state == states.DE,
            delaware_budget,
            max_(
                gross
                - washington_excluded
                - texas_excluded
                - florida_excluded
                - colorado_excluded
                - oregon_excluded
                - va_aa_excluded,
                0,
            ),
        )
