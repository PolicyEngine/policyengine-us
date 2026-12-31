from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.income.person.capital_gains._entered_cents import (
    entered_amount,
    sum_of_entered_amounts,
)


class az_property_tax_credit_capital_gains(Variable):
    value_type = float
    entity = Person
    label = "Arizona property tax credit capital gains and losses"
    unit = USD
    definition_period = YEAR
    documentation = (
        "A household member's gains and losses from the sale or exchange of "
        "property for the Arizona property tax credit (Form 140PTC Part 1 line D): "
        "the year's gains and losses combined, including capital gain "
        "distributions, with a net loss counted only up to the per-member limit. "
        "No prior-year capital loss carryover is used: the long-term and "
        "short-term carryovers that long_term_capital_gains and "
        "short_term_capital_gains net are added back, including unused losses "
        "transferred by a terminating estate or trust."
    )
    reference = [
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R15-2C-502",
        "https://azdor.gov/sites/default/files/2023-03/RULINGS_INDV_2012_itr12-1.pdf#page=2",
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140PTCi.pdf#page=4",
        "https://www.law.cornell.edu/uscode/text/26/852#b_3_B",
        "https://www.law.cornell.edu/uscode/text/26/1212#b_1",
        "https://www.law.cornell.edu/cfr/text/26/1.642(h)-1",
    ]
    defined_for = StateCode.AZ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.az.tax.income.credits.property_tax
        # A.A.C. R15-2C-502(C)(3): "Income from capital gains is the net capital
        # gains and losses for each member of the household. Net losses are
        # limited to $1,500 for each household member." The limit applies to
        # each member separately, not to the return as the federal limit does.
        # Capital gain distributions reported without Schedule D are long-term
        # capital gains (26 U.S.C. 852(b)(3)(B)), so they are combined with the
        # member's other gains and losses before the limit.
        # ITR 12-1 item (7): a prior-year capital loss carryover cannot reduce
        # the year's gains. long_term_capital_gains and short_term_capital_gains
        # include the year's carryovers (26 U.S.C. 1212(b)(1)) as losses, as
        # Schedule D lines 15 and 7 do, so both are added back to give the
        # year's own net gain or loss.
        # Reg. 1.642(h)-1(a) transfers a terminating estate/trust's unused
        # capital loss as a carryover, so final Form 1041 K-1 box 11 code C and
        # D losses are in this addback.
        long_term = entered_amount(
            person("total_long_term_capital_loss_carryover", period)
        )
        short_term = entered_amount(
            person("total_short_term_capital_loss_carryover", period)
        )
        carryover = max_(0, long_term) + max_(0, short_term)
        distributions = entered_amount(person("non_sch_d_capital_gains", period))
        # A total that the member entered for the year counts, zero included:
        # an earlier year's short-term or long-term gains can still project to
        # this year. The member's own parts count where capital_gains is zero
        # only because another person entered it.
        enters_total = person("uses_entered_capital_gains", period) | entered_by_person(
            person, "capital_gains", period
        )
        gains = where(
            enters_total,
            entered_amount(person("capital_gains", period)),
            sum_of_entered_amounts(
                person,
                period,
                ["short_term_capital_gains", "long_term_capital_gains"],
            ),
        )
        # The credit's schedules start and end at whole dollars, so every part
        # of line D is read in whole cents and added in double precision.
        net_capital_gain = np.round(gains + distributions + carryover, 2)
        return max_(net_capital_gain, -p.capital_loss_limit)
