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
        status_test = "is_medicaid_immigration_status_eligible"
        if (
            period.start.year == 2014
            and has_input_for_period(person.simulation, conditions, period)
            and not has_input_for_period(person.simulation, status_test, period)
        ):
            # A candidate supplied as meeting the credit's conditions meets
            # them through this exception if Medicaid turns the status down,
            # and otherwise through advance payments.
            # 8 USC 1641(b) had the qualified statuses of the 2015 list in 2014
            # too. 8 USC 1613 bars them for five years, but not refugees.
            p = parameters("2015-01-01").gov.hhs.medicaid.eligibility
            status = immigration_status.decode_to_str()
            past_bar = (
                person("years_since_us_entry", period) >= p.five_year_bar_years
            ) | np.isin(status, p.bar_exempt_immigration_statuses)
            medicaid_accepts = past_bar & np.isin(
                status, p.eligible_immigration_statuses
            )
            return tax_unit.any(
                candidate & person(conditions, period) & ~medicaid_accepts
            )
        medicaid_ineligible_due_to_status = ~person(status_test, period)
        return tax_unit.any(candidate & medicaid_ineligible_due_to_status)
