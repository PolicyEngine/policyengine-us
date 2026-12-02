from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_ira_contributions,
)
from policyengine_us.variables.household.expense.retirement._roth_ira_phaseout import (
    roth_ira_phased_limit,
)


class IRAContributionAllocation:
    """Allocate contributions and shared compensation for a given Roth phaseout."""

    def __init__(self, person, period, parameters):
        self.tax_unit = person.tax_unit
        self.filer = person("is_tax_unit_head_or_spouse", period)
        self.joint = self.tax_unit("tax_unit_is_joint", period)
        self.claimant = person("is_tax_unit_head", period) | (
            person("is_tax_unit_spouse", period) & self.joint
        )
        self.compensation = person("ira_compensation", period)
        self.spouse_compensation = self.other_spouse_amount(self.compensation)
        self.shares_compensation = (
            self.joint & self.filer & (self.compensation < self.spouse_compensation)
        )
        p = parameters(period).gov.irs.gross_income.retirement_contributions
        self.dollar_limit = (
            p.limit.ira
            + (person("age", period) >= p.catch_up.age_threshold) * p.catch_up.limit.ira
        )
        self.own_limit = min_(self.dollar_limit, self.compensation)
        self.phase_out = p.roth_ira.phase_out

        supplied = supplied_ira_contributions(person, period)
        self.supplied_traditional = supplied["traditional_ira_contributions"]
        self.supplied_roth = supplied["roth_ira_contributions"]
        self.age_eligible = person("traditional_ira_age_eligible", period)
        self.desired_traditional = (
            person("traditional_ira_contributions_desired", period) * self.age_eligible
            if self.supplied_traditional is None
            else 0
        )
        self.desired_roth = (
            person("roth_ira_contributions_desired", period)
            if self.supplied_roth is None
            else 0
        )
        self.recorded_total = (
            0
            if self.supplied_traditional is None
            else max_(0, self.supplied_traditional)
        ) + (0 if self.supplied_roth is None else max_(0, self.supplied_roth))
        desired_total = self.desired_traditional + self.desired_roth
        self.denominator = where(desired_total > 0, desired_total, 1)

    def other_spouse_amount(self, amount):
        return self.tax_unit.sum(amount * self.filer) - amount

    def generated_scale(self, limit):
        return min_(max_(0, limit - self.recorded_total) / self.denominator, 1)

    def traditional_amount(self, scale):
        if self.supplied_traditional is not None:
            return self.supplied_traditional
        return self.desired_traditional * scale

    def shared_compensation_limit(self, fraction):
        # The higher earner uses their own compensation. Only the Roth
        # contribution that survives the MAGI cap uses up that compensation.
        own_scale = self.generated_scale(self.own_limit)
        own_traditional = (
            min_(max_(0, self.traditional_amount(own_scale)), self.own_limit)
            * self.age_eligible
        )
        if self.supplied_roth is None:
            own_roth = max_(
                0,
                min_(
                    self.desired_roth * own_scale,
                    roth_ira_phased_limit(self.own_limit, fraction, self.phase_out),
                ),
            )
        else:
            own_roth = max_(0, self.supplied_roth)
        spouse_contributions = self.other_spouse_amount(own_traditional + own_roth)
        return self.compensation + self.shares_compensation * max_(
            0, self.spouse_compensation - spouse_contributions
        )

    def traditional_deduction(self, fraction, deductible_limit):
        compensation = self.shared_compensation_limit(fraction)
        contributions = self.traditional_amount(
            self.generated_scale(min_(compensation, self.dollar_limit))
        )
        deduction = max_(0, min_(contributions, min_(compensation, deductible_limit)))
        return self.tax_unit.sum(deduction * self.claimant * self.age_eligible)
