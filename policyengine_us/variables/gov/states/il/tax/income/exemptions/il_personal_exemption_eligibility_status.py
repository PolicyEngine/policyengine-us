from policyengine_us.model_api import *


class ILPersonalExemptionEligibilityStatus(Enum):
    BOTH_ELIGIBLE = 1
    PARTIALLY_ELIGIBLE = 2
    NOT_ELIGIBLE = 3


class il_personal_exemption_eligibility_status(Variable):
    value_type = Enum
    possible_values = ILPersonalExemptionEligibilityStatus
    default_value = ILPersonalExemptionEligibilityStatus.NOT_ELIGIBLE
    entity = TaxUnit
    label = "Whether The Tax Unit Is Eligible For The Illinois Personal Exemption"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://www.ilga.gov/Documents/legislation/ilcs/documents/003500050K204.htm"
    )

    def formula(tax_unit, period, parameters):
        # 35 ILCS 5/204(b) uses actual claims, unlike the Line 10a chart.
        # Each claimed filer adds one basic amount to the income limit.
        amount = parameters(period).gov.states.il.tax.income.exemption.personal
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        person = tax_unit.members
        claimed = person("claimed_as_dependent_on_another_return", period)
        head = tax_unit.any(person("is_tax_unit_head", period) & claimed)
        spouse = tax_unit.any(person("is_tax_unit_spouse", period) & claimed)
        claimed_count = where(
            joint, head.astype(int) + spouse.astype(int), (head | spouse).astype(int)
        )
        over_limit = tax_unit("il_base_income", period) > amount * claimed_count
        exemptions = where(joint, 2, 1) - where(over_limit, claimed_count, 0)

        return select(
            [exemptions == 2, exemptions == 1],
            [
                ILPersonalExemptionEligibilityStatus.BOTH_ELIGIBLE,
                ILPersonalExemptionEligibilityStatus.PARTIALLY_ELIGIBLE,
            ],
            default=ILPersonalExemptionEligibilityStatus.NOT_ELIGIBLE,
        )
