from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)


class va_medicaid_worker_deemed_parent_resources(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = "Virginia parental resources deemed at MEDICAID WORKS entry"
    definition_period = MONTH
    documentation = (
        "Report the agency-deemed amount for special parent allocations. For "
        "applicants sharing parents, divide the excess above the parents' "
        "protected resources among applying children."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=104",
        "https://www.law.cornell.edu/cfr/text/20/416.1202",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.VA
        resources = max_(
            worker_value(
                person, period, parameters, "medicaid_worker_buy_in_resources"
            ),
            0,
        )
        total, parents, pool = _ssi_parental_resource_pool(
            person, period.this_year, resources
        )
        applying = (
            (person("monthly_age", period) < p.parent_resource_age)
            & person("va_medicaid_worker_abd_applicant", period)
            & ~person("medicaid_worker_buy_in_continuing", period)
            & (parents > 0)
        )
        share_count = np.bincount(pool, weights=applying)[pool]
        protected = where(parents > 1, p.resources[1], p.resources[0])
        return where(applying, max_(total - protected, 0) / max_(share_count, 1), 0)
