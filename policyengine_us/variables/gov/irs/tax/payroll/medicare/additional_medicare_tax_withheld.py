from policyengine_us.model_api import *


class additional_medicare_tax_withheld(Variable):
    value_type = float
    entity = Person
    label = "Additional Medicare Tax withheld from wages"
    documentation = "Additional Medicare Tax an employer withholds from the employee's wages. This can differ from the tax unit's additional_medicare_tax liability, which is reconciled on Form 8959. The model treats each person's aggregate wages as paid by one employer because wages are not split by employer."
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s3102/#f-1",
        "https://www.ecfr.gov/current/title-26/section-31.3102-4#p-31.3102-4(a)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.payroll.medicare.additional
        # Employers withhold on wages above the threshold without regard to
        # filing status, a spouse's wages or wages from other employers.
        # Wages are not split by employer, so this treats them as paid by one.
        wages = person("payroll_tax_gross_wages", period)
        return p.rate * max_(wages - p.withholding_threshold, 0)
