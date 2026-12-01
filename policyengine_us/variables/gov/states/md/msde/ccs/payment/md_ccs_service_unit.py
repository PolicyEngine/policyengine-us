from policyengine_us.model_api import *


class MDCCSServiceUnit(Enum):
    UNIT_1 = "1 Unit (3 hours or less per day)"
    UNIT_2 = "2 Units (more than 3 to less than 6 hours per day)"
    UNIT_3 = "3 Units (6 or more hours per day)"


class md_ccs_service_unit(Variable):
    value_type = Enum
    entity = Person
    possible_values = MDCCSServiceUnit
    default_value = MDCCSServiceUnit.UNIT_3
    definition_period = MONTH
    defined_for = StateCode.MD
    label = "Maryland CCS service unit category"
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.02",
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.11",
    )

    def formula(person, period, parameters):
        hours_per_day = person("childcare_hours_per_day", period.this_year)
        p = parameters(period).gov.states.md.msde.ccs.copay
        units = p.unit_hours.calc(hours_per_day)
        return select(
            [units == 3, units == 2],
            [MDCCSServiceUnit.UNIT_3, MDCCSServiceUnit.UNIT_2],
            default=MDCCSServiceUnit.UNIT_1,
        )

    def formula_2022_05_01(person, period, parameters):
        hours_per_day = person("childcare_hours_per_day", period.this_year)
        # Non-finite hours use the same unit as zero hours.
        hours_per_day = where(np.isfinite(hours_per_day), hours_per_day, 0)
        p = parameters(period).gov.states.md.msde.ccs.copay
        return select(
            [
                hours_per_day >= p.three_unit_minimum_hours,
                hours_per_day > p.one_unit_maximum_hours,
            ],
            [MDCCSServiceUnit.UNIT_3, MDCCSServiceUnit.UNIT_2],
            default=MDCCSServiceUnit.UNIT_1,
        )
