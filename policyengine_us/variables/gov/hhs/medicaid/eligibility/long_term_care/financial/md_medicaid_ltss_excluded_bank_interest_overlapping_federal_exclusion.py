from policyengine_us.model_api import *


class md_medicaid_ltss_excluded_bank_interest_overlapping_federal_exclusion(Variable):
    value_type = float
    entity = Person
    label = (
        "Maryland excluded bank interest already excluded under federal SSI "
        "interest/dividend rules"
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly amount of md_medicaid_ltss_excluded_bank_interest "
        "that is already excluded under 42 U.S.C. § 1382a(b)(23) / 20 CFR "
        "§ 416.1124(c)(22). When unspecified (-1), Maryland fails closed by "
        "treating up to min(interest, federal_interest_and_dividend_exclusion) "
        "as overlapping so bank interest covered by both exclusions is never "
        "deducted twice when countable dividends are present. Set to 0 (or the "
        "exact overlapping amount >= 0) when bank interest is federally "
        "countable (e.g., interest on retained retroactive SSI/RSDI benefits "
        "under SSA POMS SI 01130.600) while dividends are federally excluded, "
        "so SPA MD-09-03 / COMAR 10.09.24.07J(26) and 42 U.S.C. § 1382a(b)(23) "
        "apply independently."
    )
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.07",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MD/MD-09-03-Att.pdf#page=2",
        "https://www.ssa.gov/OP_Home/ssact/title16b/1612.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0501130600",
    )

    def formula(person, period, parameters):
        return -1
