from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.reported_qualified_tips import (
    TIP_BUSINESS_INCOME_SOURCES,
    single_tip_business,
)


class reported_qbi_tips(Variable):
    value_type = float
    entity = Person
    label = "Reported qualified tips included in qualified business income"
    documentation = (
        "The portion of qualified tips included in "
        "non-SSTB qualified business income, before the return-level deduction "
        "limits. Supply this amount for mixed sources or multiple businesses "
        "whose tips are not identifiable from aggregate income. It can be "
        "positive when an unrelated loss makes total business income negative. "
        "The default assigns tips to business income only for a sole reported "
        "Schedule C, partnership or farm with no wages. Leave at -1 to use "
        "the default."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    reference = "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=101"


def qualified_tips_in_qbi(person, period, qualified_tips):
    reported = person("reported_qbi_tips", period)
    use_default = reported < 0
    if not np.any(use_default & (qualified_tips > 0)):
        return max_(0, reported)

    profits, single_business = single_tip_business(person, period)
    in_qbi = np.any(
        [
            (profit > 0) & person(qualified, period)
            for profit, (_, qualified) in zip(profits, TIP_BUSINESS_INCOME_SOURCES)
        ],
        axis=0,
    )
    inferred = qualified_tips * (single_business & in_qbi)
    return where(use_default, inferred, reported)
