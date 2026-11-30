from policyengine_us.model_api import *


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
        "model computes for a group goes to its reported recipient when supplied. "
        "Without a reported recipient, the oldest member receives a payment "
        "from a group that spans families. Within one family, an unassigned "
        "payment is split equally among the paying group's members. "
        "The variable covers people of every "
        "age, while Census asks the income questions of people 15 and older "
        "and records SSI paid for a younger child in a parent's or guardian's "
        "SSI income. The model has no separate variable for three sources "
        "Appendix A lists: Black lung payments, military family allotments "
        "and foreign government pensions; the default data puts the survey's "
        "Black lung disability payments in disability_benefits. It has "
        "foster child payments only for Los Angeles County, "
        "and no variable for interest credited inside retirement accounts, "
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
        for item in sources:
            for name in sources[item]:
                entity = person.entity.get_variable(name).entity
                if entity.is_person:
                    person_level.append(name)
                else:
                    group_level.setdefault(entity.key, []).append(name)
        total = add(person, period, person_level)
        family_id = person.family.members_entity_id
        reported_recipient = person("census_group_income_recipient", period)
        age = person("age", period)
        for entity_key, names in group_level.items():
            group = person.simulation.populations[entity_key]
            group_income = sum(group(name, period) for name in names)
            first_family = group.project(group.value_from_first_person(family_id))
            crosses_families = group.any(family_id != first_family)
            has_reported_recipient = group.any(reported_recipient)
            eligible = reported_recipient | ~group.project(has_reported_recipient)
            recipient = person.get_rank(group, -age, eligible) == 0
            share = where(
                group.project(crosses_families | has_reported_recipient),
                recipient,
                1 / group.project(group.nb_persons()),
            )
            total = total + group.project(group_income) * share
        return total
