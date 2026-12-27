from policyengine_us.model_api import *


class ia_fip_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets Iowa FIP immigration status requirements"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9",
        "https://www.legis.iowa.gov/docs/iac/rule/441.40.21.pdf#page=2",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period.this_year)
        is_citizen = status == status.possible_values.CITIZEN
        is_qualified = person("is_citizen_or_legal_immigrant", period.this_year)
        p = parameters(period).gov
        bar_exempt = np.isin(
            status.decode_to_str(), p.states.ia.dhs.fip.bar_exempt_immigration_statuses
        )
        exception = person("ia_fip_immigration_exception", period)
        e = exception.possible_values
        admitted_by_exception = (
            (exception == e.US_NATIONAL)
            | (exception == e.BATTERED_NONCITIZEN)
            | (exception == e.AMERASIAN)
            | (exception == e.TRAFFICKING_VICTIM)
            | (exception == e.IRAQI_AFGHAN_IMMIGRANT)
        )
        bar_exempt = (
            bar_exempt
            | (exception == e.PRE_1996_RESIDENT)
            | (exception == e.MILITARY_RELATIVE)
            | person("ia_fip_qualifying_military_service", period)
        )
        years_in_us = person("years_since_us_entry", period.this_year)
        years = p.hhs.tanf.five_year_bar_years
        entry = person("ia_fip_qualified_entry_date", period.this_year)
        latest_entry = np.datetime64(period.start.offset(-years, "year").date)
        entry_unknown = entry == np.datetime64(date.min)
        # Exemptions from the wait still need qualified status to have begun.
        is_qualified = is_qualified & (
            entry_unknown | (entry <= np.datetime64(period.start.date))
        )
        waited = where(
            entry_unknown,
            years_in_us >= years,
            entry <= latest_entry,
        )
        return (
            is_citizen | admitted_by_exception | (is_qualified & (bar_exempt | waited))
        )
