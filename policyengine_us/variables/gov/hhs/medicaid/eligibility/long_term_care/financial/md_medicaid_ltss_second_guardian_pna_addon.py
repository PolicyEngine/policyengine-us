from policyengine_us.model_api import *


class md_medicaid_ltss_second_guardian_pna_addon(Variable):
    value_type = float
    entity = Person
    label = "Maryland second distinct guardian monthly fee addition to PNA"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly billed guardianship fee for the second distinct guardian "
        "(when one individual serves as guardian of the person and a different "
        "individual serves as guardian of the property) under Md. Code, "
        "Health-Gen. § 15-122.3(c)(2) (2016 Md. Laws ch. 390, eff. Oct. 1, "
        "2016) and COMAR 10.09.24.10D(3)(d)-(4). Under the enacted statute "
        "and regulation (governing over the lesser-of-court-ordered-fee "
        "wording in Approved SPA MD-16-0003 p. 6; see conflict "
        "us-md:medicaid-ltss-guardianship-fee-flat-vs-lesser-of-billed), any "
        "positive monthly bill from the second distinct guardian adds a flat "
        "$50/month allowance (for $100/month total across two distinct "
        "guardians). A monthly formula resets this input to 0 in unspecified "
        "months."
    )
    reference = (
        "https://mgaleg.maryland.gov/2016RS/chapters_noln/Ch_390_sb0449T.pdf#page=3",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MD/MD-16-0003.pdf#page=6",
    )

    def formula(person, period, parameters):
        return 0
