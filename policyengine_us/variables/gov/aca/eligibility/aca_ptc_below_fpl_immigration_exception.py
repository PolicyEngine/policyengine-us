from policyengine_us.model_api import *


class aca_ptc_below_fpl_immigration_exception(Variable):
    value_type = bool
    entity = TaxUnit
    label = "ACA PTC below-FPL immigration exception"
    definition_period = YEAR
    reference = [
        "https://uscode.house.gov/us/usc/t26/s36B/#c-1-B",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-2#b_5",
    ]

    def formula(tax_unit, period, parameters):
        in_effect = parameters(period).gov.aca.below_fpl_immigration_exception_in_effect
        below_fpl = tax_unit("aca_magi_fraction", period) < 1

        person = tax_unit.members
        immigration_status = person("immigration_status", period)
        non_citizen = immigration_status != immigration_status.possible_values.CITIZEN
        aca_lawfully_present = person("is_aca_ptc_immigration_status_eligible", period)

        # 26 CFR 1.36B-2(b)(5): "the taxpayer or a member of the taxpayer's
        # family" must be the lawfully present, Medicaid-ineligible person.
        tax_family_member = person("is_aca_tax_family_member", period)
        candidate = (
            tax_unit.project(in_effect & below_fpl)
            & tax_family_member
            & non_citizen
            & aca_lawfully_present
        )
        # The Medicaid immigration rules start in 2015. Read them only for a
        # candidate, so that 2014 coverage of everyone else needs none.
        if not candidate.any():
            return tax_unit.any(candidate)
        conditions = "is_aca_ptc_eligible_before_premium"
        if period.start.year == 2014 and has_input_for_period(
            person.simulation, conditions, period
        ):
            # A candidate supplied as meeting the credit's conditions meets
            # them through this exception.
            return tax_unit.any(candidate & person(conditions, period))
        medicaid_ineligible_due_to_status = ~person(
            "is_medicaid_immigration_status_eligible", period
        )
        return tax_unit.any(candidate & medicaid_ineligible_due_to_status)
