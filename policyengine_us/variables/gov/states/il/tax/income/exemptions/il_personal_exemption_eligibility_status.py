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
    reference = "https://tax.illinois.gov/content/dam/soi/en/web/tax/forms/incometax/documents/2024/individual/il-1040-instr.pdf#page=8"

    def formula(tax_unit, period, parameters):
        # IL-1040 instructions, chart for Line 10a. Each filer has one
        # exemption. A filer whom someone else can claim as a dependent loses
        # it when base income exceeds one exemption amount for each such filer.
        amount = parameters(period).gov.states.il.tax.income.exemption.personal
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        head = tax_unit("head_is_dependent_elsewhere", period)
        spouse = tax_unit("spouse_is_dependent_elsewhere", period)
        claimable = where(
            joint, head.astype(int) + spouse.astype(int), (head | spouse).astype(int)
        )
        over_limit = tax_unit("il_base_income", period) > amount * claimable
        exemptions = where(joint, 2, 1) - where(over_limit, claimable, 0)

        return select(
            [exemptions == 2, exemptions == 1],
            [
                ILPersonalExemptionEligibilityStatus.BOTH_ELIGIBLE,
                ILPersonalExemptionEligibilityStatus.PARTIALLY_ELIGIBLE,
            ],
            default=ILPersonalExemptionEligibilityStatus.NOT_ELIGIBLE,
        )
