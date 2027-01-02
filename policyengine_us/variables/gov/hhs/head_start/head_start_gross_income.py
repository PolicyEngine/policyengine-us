from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.head_start.is_outside_head_start_family import (
    head_start_person_income,
)


class head_start_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Head Start gross income"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-45/section-1305.2"

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit, period, parameters(period).gov.hhs.head_start.income.sources
        )

    def formula_2021(spm_unit, period, parameters):
        return head_start_family_income(spm_unit, period, parameters)


def head_start_family_income(spm_unit, period, parameters):
    p = parameters(period).gov.hhs.head_start.income
    person = spm_unit.members
    income = add(spm_unit, period, p.sources)
    for source in p.business_sources:
        income = income + spm_unit.sum(max_(person(source, period), 0))
    outside = person("is_outside_head_start_family", period)
    return income - spm_unit.sum(
        head_start_person_income(person, period, parameters) * outside
    )
