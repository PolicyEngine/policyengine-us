from policyengine_us.model_api import *


class ri_ui_consecutive_claim_weeks(Variable):
    documentation = """
    Confirm each year that weeks_unemployed counts consecutive claimed
    weeks from unemployment_insurance_benefit_year_start_day, including
    the waiting week. Leave false if there were gaps or the dates are unknown.
    """

    value_type = bool
    entity = Person
    label = "Consecutive Rhode Island UI claim weeks from the benefit year start"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.RI
    reference = "https://rules.sos.ri.gov/Regulations/part/260-40-05-1"

    def calculate_output(simulation, variable_name, period):
        # An output hook prevents Core from carrying confirmation forward.
        return simulation.calculate(variable_name, period)


class ri_ui_dependent_allowance_weeks(Variable):
    documentation = """
    Weeks carrying Rhode Island UI dependents' allowances.

    Only one claimant may take the allowance for a dependent in a week
    (§ 28-44-6(b)(5)), and no other claimant may take it for a week in which
    the claimant who first established a benefit year receives benefits
    (260-RICR-40-05-1 § 1.24(B)). Enter each spouse's Sunday start in
    unemployment_insurance_benefit_year_start_day and confirm
    ri_ui_consecutive_claim_weeks for both. For different starts and
    complete schedules within the year, the later claimant loses only
    weeks paid to both. Otherwise assume simultaneous starts and give
    the head priority. A head who is not monetarily eligible, for
    example for failing the § 28-44-11(b)(2) test for a later benefit year, has
    no payable weeks, so a claiming spouse receives the allowance in all of the
    spouse's payable weeks. The custody and physical-possession tiebreak of
    § 28-44-6(b)(5) is not modeled.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI dependents' allowance weeks"
    unit = "week"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://rules.sos.ri.gov/Regulations/part/260-40-05-1",
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        payable_weeks = person("ri_ui_payable_weeks", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        head_payable_weeks = tax_unit.max(payable_weeks * head)
        spouse_payable_weeks = tax_unit.max(payable_weeks * spouse)

        start = person("unemployment_insurance_benefit_year_start_day", period)
        consecutive = person("ri_ui_consecutive_claim_weeks", period)
        claimed = person("weeks_unemployed", period)
        waiting = parameters(
            period
        ).gov.states.ri.dlt.unemployment_insurance.waiting_weeks
        first_sunday = 7 - period.start.date.weekday()
        complete = (
            consecutive
            & (start >= first_sunday)
            & ((start - first_sunday) % 7 == 0)
            & (claimed == np.floor(claimed))
            & (start + 7 * claimed - 1 <= period.days)
            & (payable_weeks == np.floor(payable_weeks))
            & (payable_weeks + waiting <= claimed)
        )
        # Both spans skip the same waiting week, so their start gap is
        # unchanged. A zero gap reproduces simultaneous starts, head first.
        head_start = tax_unit.max(where(head & complete, start, 0))
        spouse_start = tax_unit.max(where(spouse & complete, start, 0))
        dated = (head_start > 0) & (spouse_start > 0)
        gap = where(dated, (spouse_start - head_start) / 7, 0)
        # Only the earlier claimant's remaining paid weeks can overlap.
        displaced = where(
            gap < 0,
            head * max_(spouse_payable_weeks + gap, 0),
            spouse * max_(head_payable_weeks - gap, 0),
        )
        return where(head | spouse, max_(payable_weeks - displaced, 0), 0)
