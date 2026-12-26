"""Allocation of shared children's allowances between UI claimants."""

from policyengine_us.model_api import max_, where


def spouse_weeks_after_head(person, period, paid_weeks):
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    head_weeks = person.tax_unit.max(head * paid_weeks)
    return where(spouse, max_(paid_weeks - head_weeks, 0), 0)
