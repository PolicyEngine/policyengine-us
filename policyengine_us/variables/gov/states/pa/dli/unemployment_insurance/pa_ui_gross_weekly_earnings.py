from policyengine_us.model_api import *


class pa_ui_gross_weekly_earnings(Variable):
    """Direct input of remuneration for services in one representative claimed week under Pennsylvania Unemployment Compensation Law §§ 4(u) and 404(d)(1)(i) (43 P.S. §§ 753(u), 804(d)(1)(i)).

    Enter the gross remuneration paid or payable for services performed in a
    claimed week. It applies to every claimed week, the waiting week
    included; claims whose weeks have different earnings are not modeled.
    For example, enter $31 here for a claimed week with $31 of part-time
    earnings; it does not belong in base-period wages. Vacation pay, severance
    pay and pensions, which § 404(d) also deducts, are not modeled.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=36",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/reduced-work-hours-faqs.html",
    )
