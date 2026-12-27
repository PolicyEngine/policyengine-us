from policyengine_us.model_api import *


class az_medicaid_ltss_excluded_resource_countable_interest(Variable):
    value_type = float
    entity = Person
    label = "Arizona Medicaid LTSS countable interest or dividends from resources excluded under 42 U.S.C. § 1382b(a)"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest or dividend income earned on a resource excluded "
        "under 42 U.S.C. § 1382b(a) (such as retained retroactive Title II or "
        "SSI benefits during their nine-month resource exclusion under "
        "§ 1382b(a)(7) and SSA POMS SI 01130.600) that is NOT independently "
        "excluded by another provision of 42 U.S.C. § 1382a(b) (such as "
        "§ 1382a(b)(16) for accumulated burial-space purchase agreement "
        "interest, § 1382a(b)(21) for interest earned on qualifying dedicated "
        "SSI accounts under § 1383(a)(2)(F), or § 1382a(b)(23)) and is "
        "ALREADY INCLUDED in reported interest/dividend and gross unearned "
        "income. Under 42 U.S.C. § 1382a(b)(23) (incorporated by A.A.C. "
        "R9-28-408(B)) and SSA POMS SI 00830.500(C), interest and dividends "
        "are excluded when earned on countable resources or resources excluded "
        "under federal statutes other than § 1613(a) (including separately "
        "designated burial funds under § 1382b(d)(1)); for § 1382b(a) "
        "excluded resources, check the specific statutory exclusion before "
        "entering countable interest here (do not enter independently "
        "excluded interest such as § 1382a(b)(21) dedicated-account interest). "
        "(Paid-out burial-space purchase agreement interest under "
        "§ 1382b(a)(2)(B) may be entered either in "
        "az_medicaid_ltss_burial_space_agreement_paid_out_interest or here, "
        "without double-entering.) A monthly formula resets this input to 0 "
        "in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382a/",
        "https://uscode.house.gov/us/usc/t42/s1382b/",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501130600",
        "https://apps.azsos.gov/public_services/Title_09/9-28.pdf#page=24",
    )

    def formula(person, period, parameters):
        return 0
