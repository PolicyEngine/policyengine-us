from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class me_ccap_ward_charge(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.ME
    unit = USD
    label = "Monthly care charge assigned to an independent Maine CCAP child"
    documentation = (
        "A positive amount selects separate family-of-one calculations. "
        "Zero throughout the unit preserves the family calculation."
    )
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=15",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=13",
    )

    def formula(person, period, parameters):
        if period.start.date < date(2019, 11, 26):
            return 0
        unit = person.spm_unit
        child = person("me_ccap_eligible_child", period)
        member = person("me_ccap_family_member", period)
        independent = child & ~unit.any(member & ~child)
        if not independent.any():
            return 0

        year = period.this_year
        total = unit("spm_unit_pre_subsidy_childcare_expenses", year)
        name = "pre_subsidy_childcare_expenses"
        # Core can calculate an equal split, or supply zeros when a
        # different home itemizes. Neither assigns this household's bill.
        entered = reported(person, name, year)
        charge = where(entered, person(name, year), 0).astype(np.float64)
        agrees = (total == 0) | (
            np.rint(unit.sum(charge) * 100) == np.rint(total.astype(np.float64) * 100)
        )
        conflict = unit.any((charge < 0) | ((charge > 0) & ~child))

        hours = person("childcare_hours_per_week", year)
        attending = child & (hours > 0)
        no_care = entered & (charge == 0)
        for field in (
            "childcare_hours_per_week",
            "childcare_hours_per_day",
            "childcare_days_per_week",
        ):
            no_care |= reported(person, field, year) & (person(field, year) == 0)
        assigned = (unit.sum(attending) == 1) & ~unit.any(child & ~attending & ~no_care)
        single = assigned & attending & ~entered & ~unit.any(charge != 0)
        bill = where(single, total, where(agrees & ~conflict, charge, 0))
        override = reported(unit.reference_entity, "me_ccap_countable_income", period)
        return where(independent & ~unit.project(override), bill / MONTHS_IN_YEAR, 0)
