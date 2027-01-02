from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca._relief_cases import studies_full_time
from policyengine_us.variables.gov.local.ca.ala.ga._case import spouse_in_case
from policyengine_us.variables.gov.local.ca.scc.ga.eligibility.ca_scc_general_assistance_eligible_person import (
    meets_personal_conditions,
)

SOURCE_ALIASES = {
    "ca_smc_general_assistance_countable_for_snap": "ca_smc_general_assistance",
    "ny_safety_net_assistance_for_benefits": "ny_safety_net_assistance",
}

COUNTY_RECIPIENT_TESTS = {
    "ca_sf_caap": "ca_sf_caap_eligible_person",
    "ca_scc_general_assistance": "ca_scc_general_assistance_eligible_person",
    "ca_smc_general_assistance_countable_for_snap": "ca_smc_general_assistance_eligible_person",
}


def county_income(person, group, period, name, age, fallback):
    total = np.zeros(person.count)
    adult = person("is_adult", period)
    for month in period.get_subperiods(MONTH):
        grant = group.project(group(name, month))
        if not np.any(grant):
            continue
        available = adult & ~studies_full_time(person, month)
        counted = available & person(COUNTY_RECIPIENT_TESTS[name], month)
        # The modeled Santa Clara grant is worked out for a head or spouse.
        # A tax dependent can still be the person it's counted for here.
        eligible = (
            available & meets_personal_conditions(person, month)
            if name == "ca_scc_general_assistance"
            else counted
        )
        oldest = person.get_rank(group, -age, eligible) == 0
        share = where(group.project(group.any(eligible)), oldest, fallback)
        # Split full grants for separate single cases. A couple is one
        # case, and a reduced total doesn't tell us whose grant was cut.
        # Keep the oldest eligible payee when the shares are ambiguous.
        spouse = spouse_in_case(person, month)
        couple = group.project(group.any(counted & (spouse >= 0) & counted[spouse]))
        count = group.project(group.sum(counted))
        if name == "ca_smc_general_assistance_countable_for_snap":
            maximum = count * group.project(
                group("ca_smc_general_assistance_payment_standard", month)
            )
        elif name == "ca_scc_general_assistance":
            maximum = group.project(
                group("ca_scc_general_assistance_base_amount", month)
            )
        else:
            maximum = group.project(group("ca_sf_caap_max_grant", month))
        split = (count > 1) & ~couple & (grant == maximum)
        share = where(split, counted / max_(count, 1), share)
        total += grant * share
    return total


class census_money_income(Variable):
    value_type = float
    entity = Person
    label = "Census money income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Money income as the Census Bureau reports it from the Current "
        "Population Survey: the sum of the 18 sources in Current Population "
        "Reports P60-200 (1998), Appendix A, which the survey's subject "
        "definitions still list, before taxes. Each source is a list in "
        "gov.household.census_money_income_sources. Retirement account "
        "distributions count from age 58, as in the survey since the "
        "redesigned processing system it introduced in 2019, which covers "
        "2018 income. It leaves out capital "
        "gains, discharged debt, tax refunds and credits, lump-sum insurance "
        "payments, and noncash benefits such as SNAP, school meals, housing "
        "assistance, child care subsidies and health coverage. A benefit the "
        "model computes for a group goes to the reported recipient of that "
        "payment. Without one, a group total the model sums from one amount "
        "per person, such as an SSI state supplement, goes to members in "
        "proportion to their own amounts when any is positive. Otherwise the "
        "payment goes to the reported common recipient if supplied. An "
        "unassigned payment within one family is split equally. When the "
        "group spans families, D.C. POWER first goes to a tax unit head or "
        "spouse who meets its personal conditions, when the model finds one: "
        "to one who is incapable of self-care, if any, and otherwise to the "
        "oldest. Without one, D.C. POWER, like TANF, goes to the oldest "
        "adult sharing a family and SPM unit with a child, when available. "
        "Across families, San Francisco CAAP and Santa Clara and San Mateo "
        "General Assistance go to the oldest eligible adult each month, "
        "splitting the full modeled grant equally among unmarried eligible adults. In "
        "Santa Clara and San Francisco that gives each less than a full single "
        "grant. Otherwise, as "
        "for other unassigned payments, they go to the oldest member. "
        "The variable covers people of every "
        "age, while Census asks the income questions of people 15 and older "
        "and records SSI paid for a younger child in a parent's or guardian's "
        "SSI income. The model has no separate variable for three sources "
        "Appendix A lists: Black lung payments, military family allotments "
        "and foreign government pensions; the default data puts the survey's "
        "Black lung disability payments in disability_benefits. Other "
        "income counts two foster child payments, California's infant "
        "supplement and expectant parent payment, which cover every county in "
        "the state. The model has no variable for interest credited inside "
        "retirement accounts, "
        "which the survey has counted as interest since the 1988 CPS ASEC."
    )
    reference = (
        # PDF pages 1-3
        "https://www2.census.gov/programs-surveys/cps/methodology/Appendix%20A%20P60-200%20income%20measurement%20definition.pdf#page=1",
        "https://www.census.gov/programs-surveys/cps/technical-documentation/subject-definitions.html",
        # SSI received on behalf of a disabled or blind child (RESNSSI1 and
        # RESNSSI2, codes 3 and 4).
        "https://www2.census.gov/programs-surveys/cps/datasets/2026/march/asec2026_ddl_pub_full.pdf#page=51",
        # Retirement account interest in total income.
        "https://www.census.gov/content/dam/Census/library/working-papers/2019/demo/sehsd-wp2019-18.pdf#page=6",
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.household.census_money_income_sources
        person_level = []
        group_level = {}
        # Group totals that add exactly one person-level variable, such as
        # ca_state_supplement, which adds ca_state_supplement_person.
        person_parts = {}
        for item in sources:
            for name in sources[item]:
                variable = person.entity.get_variable(name)
                if variable.entity.is_person:
                    person_level.append(name)
                    continue
                group_level.setdefault(variable.entity.key, []).append(name)
                parts = variable.adds
                if (
                    isinstance(parts, list)
                    and len(parts) == 1
                    and person.entity.get_variable(parts[0]).entity.is_person
                ):
                    person_parts[name] = parts[0]
        total = add(person, period, person_level)
        family_id = person.family.members_entity_id
        common_recipient = person("census_group_income_recipient", period)
        sources_received = person("census_group_income_sources_received", period)
        # A shortcut, not a population-wide rule: with no reported payee
        # anywhere, every payment keeps the share set below.
        delimited_sources = None
        if np.any(sources_received != ""):
            # Delimit each name so a substring cannot match another source.
            names = np.char.replace(sources_received.astype(str), " ", "")
            delimited_sources = np.char.add(np.char.add(",", names), ",")
        age = person("age", period)
        for entity_key, group_sources in group_level.items():
            group = person.simulation.populations[entity_key]
            first_family = group.project(group.value_from_first_person(family_id))
            crosses_families = group.project(group.any(family_id != first_family))
            has_common_recipient = group.project(group.any(common_recipient))
            common_share = where(
                crosses_families | has_common_recipient,
                person.get_rank(group, -age, common_recipient | ~has_common_recipient)
                == 0,
                1 / group.project(group.nb_persons()),
            )
            for name in group_sources:
                share = common_share
                if name in ("tanf", "dc_power") and np.any(
                    crosses_families & ~has_common_recipient
                ):
                    # Prefer an adult whose Census family includes a child in
                    # this paying SPM unit. This infers a likely recipient; it
                    # is not a rule of either program. Anyone under 18 counts
                    # as a child here, including a parent.
                    child = person("is_child", period)
                    family_in_group = (
                        family_id.astype(np.int64, copy=False) * group.count
                        + group.members_entity_id
                    )
                    caregiver = ~child & np.isin(
                        family_in_group, family_in_group[child]
                    )
                    has_caregiver = group.project(group.any(caregiver))
                    share = where(
                        crosses_families & ~has_common_recipient & has_caregiver,
                        person.get_rank(group, -age, caregiver) == 0,
                        share,
                    )
                    if name == "dc_power":
                        # First choice for POWER: a head or spouse who meets
                        # its personal conditions in any month. Those cover
                        # more than parents (D.C. Code § 4-205.72a(a)(5):
                        # caretakers aged 60 or older). When one parent is
                        # incapacitated, the model finds both eligible, so
                        # prefer the incapacitated one (§ 4-205.72(b)(2)).
                        # The model does not know who applied.
                        qualifies = any_month(
                            person, period, ["dc_power_head_or_spouse_eligible"]
                        )
                        incapacitated = qualifies & person(
                            "is_incapable_of_self_care", period
                        )
                        recipient = where(
                            group.project(group.any(incapacitated)),
                            incapacitated,
                            qualifies,
                        )
                        share = where(
                            crosses_families
                            & ~has_common_recipient
                            & group.project(group.any(recipient)),
                            person.get_rank(group, -age, recipient) == 0,
                            share,
                        )
                if name in person_parts:
                    # The payable total, which can differ from the sum of the
                    # person amounts (an eligibility test on the group, or a
                    # total supplied as data), goes to members in proportion
                    # to their own amounts.
                    amount = add(person, period, [person_parts[name]])
                    group_amount = group.project(group.sum(amount))
                    positive = group_amount > 0
                    share = where(
                        positive,
                        amount / where(positive, group_amount, 1),
                        share,
                    )
                has_reported = False
                if delimited_sources is not None:
                    reported = np.char.find(delimited_sources, f",{name},") >= 0
                    if name in SOURCE_ALIASES:
                        alias = SOURCE_ALIASES[name]
                        reported |= np.char.find(delimited_sources, f",{alias},") >= 0
                    has_reported = group.project(group.any(reported))
                    share = where(
                        has_reported,
                        person.get_rank(group, -age, reported) == 0,
                        share,
                    )
                amount = group.project(group(name, period)) * share
                if name in COUNTY_RECIPIENT_TESTS:
                    infer = crosses_families & ~(has_common_recipient | has_reported)
                    if np.any(infer & (amount != 0)):
                        amount = where(
                            infer,
                            county_income(person, group, period, name, age, share),
                            amount,
                        )
                total = total + amount
        return total
