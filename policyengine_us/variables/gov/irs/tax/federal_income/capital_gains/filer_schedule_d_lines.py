from collections import namedtuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)

FilerScheduleDLines = namedtuple(
    "FilerScheduleDLines", ["line_7", "line_15", "line_16"]
)


def person_schedule_d_gains(person, period):
    """Net gains from sales, before adding capital gain distributions."""
    # Keep unrounded parts when summing filers.
    short = person("short_term_capital_gains", period).astype(float)
    long = person("long_term_capital_gains", period)
    parts = short + long
    if not has_input_for_period(person.simulation, "capital_gains", period):
        return parts

    # An explicit zero yields to this person's entries for the year, but
    # overrides gains projected from an earlier year. Another person's
    # total leaves this person's normal calculation alone.
    total = person("capital_gains", period)
    own_total = entered_by_person(person, "capital_gains", period)
    current_parts = where(
        entered_by_person(person, "short_term_capital_gains", period), short, 0
    ) + where(entered_by_person(person, "long_term_capital_gains", period), long, 0)
    return where(total != 0, total, where(own_total, current_parts, parts))


def filer_schedule_d_lines(tax_unit, period):
    """Schedule D (Form 1040) lines 7, 15 and 16 of the head and spouse, shared
    by Form 1040 line 7a (filer_loss_limited_net_capital_gains), the line 16
    routing (has_qdiv_or_ltcg), net_capital_gain and the Schedule D Tax
    Worksheet.

    Line 7 is the net short-term capital gain or loss. Line 15 is the net
    long-term capital gain or loss, including capital gain distributions
    (line 13). With component-derived inputs, line 16 is lines 7 and 15
    combined (2025 Schedule D, lines 7, 13, 15 and 16).

    A tax unit dependent's gains, losses and distributions belong on the
    dependent's own return, so they are left out, as irs_gross_income leaves
    them out of adjusted gross income. Line 16 uses each filer's own total
    or components. A total supplies no holding period for lines 7 and 15.
    Summing filers directly prevents a dependent's gain from erasing a
    smaller gain in the float32 tax unit aggregate. When net_capital_gains
    differs from the computed all-member aggregate in its storage precision,
    that supplied amount covers every member, so dependents' own gains and
    losses are removed before the filers' distributions are added. An amount
    equal to the computed aggregate uses the filers' own amounts.
    An explicit aggregate override can make line 16 differ from lines 7 and
    15 combined, and the worksheet and statutory net-capital-gain paths can
    then disagree.

    Capital gain distributions reported without Schedule D
    (non_sch_d_capital_gains) are long-term capital gains (26 U.S.C.
    852(b)(3)(B)) and go on line 13 when the filer files Schedule D (2025
    Instructions for Schedule D, "Capital Gain Distributions"). They are Form
    1099-DIV box 2a amounts, which are not negative, so each filer's input is
    floored at zero here, as irs_gross_income floors it.
    """
    person = tax_unit.members
    off_return = ~on_federal_return(person, period)
    distributions = tax_unit.sum(
        ~off_return * max_(0, person("non_sch_d_capital_gains", period))
    )
    line_7 = tax_unit_non_dep_add(tax_unit, period, ["short_term_capital_gains"])
    line_15 = (
        tax_unit_non_dep_add(tax_unit, period, ["long_term_capital_gains"])
        + distributions
    )
    # A component-derived aggregate may have rounded away a filer's dollar,
    # so sum the filers directly when it matches its normal stored value.
    # A differing supplied aggregate covers every member: subtract the
    # dependents directly instead of reconciling it through a rounded total.
    net_capital_gains = tax_unit("net_capital_gains", period)
    computed_gains = add(
        tax_unit, period, ["long_term_capital_gains", "short_term_capital_gains"]
    ).astype(net_capital_gains.dtype)
    off_return_gains = tax_unit.sum(
        off_return * person("long_term_capital_gains", period)
    ) + tax_unit.sum(off_return * person("short_term_capital_gains", period))
    line_16 = where(
        net_capital_gains == computed_gains,
        tax_unit.sum(~off_return * person_schedule_d_gains(person, period))
        + distributions,
        net_capital_gains.astype(float) - off_return_gains + distributions,
    )
    return FilerScheduleDLines(line_7=line_7, line_15=line_15, line_16=line_16)
