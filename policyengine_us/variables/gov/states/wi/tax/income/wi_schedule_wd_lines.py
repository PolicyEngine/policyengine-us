from collections import namedtuple

from policyengine_us.model_api import *

WisconsinScheduleWDLines = namedtuple(
    "WisconsinScheduleWDLines", ["line_17", "line_18"]
)


def wi_schedule_wd_lines(tax_unit, period, parameters):
    """Wisconsin Schedule WD lines 17 and 18 of the head and spouse, shared by
    the 30% gain subtraction, the loss subtraction and the loss addition.

    Line 17 is the net long-term capital gain or loss, including capital gain
    distributions, which are long-term (26 U.S.C. 852(b)(3)(B)) even when
    reported without a federal Schedule D. Line 18 is the net of all capital
    gains and losses.

    These are the amounts federal adjusted gross income starts from
    (irs_gross_income and capital_losses_allowed_against_gains): a tax unit
    dependent's gains and losses are on the dependent's own return, a negative
    distribution counts as zero, and distributions count only while they are
    in federal gross income, which a reform can change.
    """
    person = tax_unit.members
    distributions = 0
    if "non_sch_d_capital_gains" in parameters(period).gov.irs.gross_income.sources:
        distributions = tax_unit.sum(
            ~person("is_tax_unit_dependent", period)
            * max_(0, person("non_sch_d_capital_gains", period))
        )
    long_term = tax_unit_non_dep_sum("long_term_capital_gains", tax_unit, period)
    all_gains = tax_unit_non_dep_sum("capital_gains", tax_unit, period)
    return WisconsinScheduleWDLines(
        line_17=long_term + distributions,
        line_18=all_gains + distributions,
    )
