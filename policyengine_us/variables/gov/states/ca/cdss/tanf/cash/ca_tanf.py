from policyengine_us.model_api import *


class ca_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Cash Benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_tanf_eligible"
    # MPP 44-315.5
    reference = "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx?ver=2024-10-31-081646-803"
    documentation = (
        "The grant is annualized from one monthly budget. The monthly grant "
        "after proration must meet the minimum to be paid."
    )

    def formula(spm_unit, period, parameters):
        maximum_payment = spm_unit("ca_tanf_maximum_payment", period)
        countable_income = spm_unit("ca_tanf_countable_income_recipient", period)
        person = spm_unit.members
        eligible_people_based_on_immigration_status = spm_unit.sum(
            person("ca_tanf_immigration_status_eligible_person", period)
        )
        spm_unit_size = spm_unit("spm_unit_size", period)
        prorated_fraction = np.zeros_like(spm_unit_size, dtype=float)
        mask = spm_unit_size != 0
        prorated_fraction[mask] = (
            eligible_people_based_on_immigration_status[mask] / spm_unit_size[mask]
        )
        benefit = max_(maximum_payment - countable_income, 0)
        # Cap benefit at maximum payment to prevent negative income
        # from inflating benefits above the maximum.
        capped_benefit = min_(benefit, maximum_payment)
        grant = prorated_fraction * capped_benefit

        # The annual grant represents a constant monthly budget.
        p = parameters(period).gov.states.ca.cdss.tanf.cash
        annual_minimum = p.minimum_grant * MONTHS_IN_YEAR
        # Compare before division so proration preserves an exact minimum grant.
        below_minimum = (
            capped_benefit * eligible_people_based_on_immigration_status
            < annual_minimum * spm_unit_size
        )
        return where((annual_minimum > 0) & below_minimum, 0, grant)
