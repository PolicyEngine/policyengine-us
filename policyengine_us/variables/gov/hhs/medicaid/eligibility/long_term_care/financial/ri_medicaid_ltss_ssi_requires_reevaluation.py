from policyengine_us.model_api import *


class ri_medicaid_ltss_ssi_requires_reevaluation(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island SSI LTSS beneficiary requires full re-evaluation due to group-size or LTSS change"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Rhode Island cash SSI beneficiary seeking institutional "
        "LTSS is subject to full income and resource re-evaluation under "
        "210-RICR-50-00-1 § 1.9(A)(1)(b) because current SSI eligibility is "
        "based on a different Medicaid group size (couple vs. individual) or "
        "there is a change in income or resources resulting from the need for "
        "or use of LTSS. When True, automatic cash-SSI protection does not "
        "apply and the applicant is evaluated under standard Rhode Island "
        "Special Income / Medically Needy rules; confirmed SSA § 1619(b) "
        "beneficiaries (medicaid_ltss_has_section_1619b_ssi_status=True) "
        "retain statutory SSI protection under 42 C.F.R. § 435.120 and "
        "210-RICR-40-15-1 regardless of this flag. Defaults to False; resets "
        "to False in unspecified months."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-1"

    def formula(person, period, parameters):
        return False
