from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)

# States whose plan sets this limit in dollars by household size, and the
# state's agency folder. The state's own `parent.in_effect` parameter
# says in which years its table replaces the national share.
DOLLAR_TABLE_AGENCIES = {
    StateCode.AK: "dpa",
    StateCode.AR: "dhs",
    StateCode.IA: "hhs",
    StateCode.IN: "fssa",
    StateCode.KY: "dcbs",
    StateCode.NC: "ncdhhs",
    StateCode.ND: "dhs",
    StateCode.NH: "dhhs",
    StateCode.NJ: "njdhs",
    StateCode.NM: "hca",
    StateCode.NV: "dwss",
    StateCode.OK: "ohca",
    StateCode.OR: "oha",
    StateCode.VT: "dvha",
    StateCode.WV: "dhhr",
}


class medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid parent income limit"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://www.dmas.virginia.gov/media/0aynyhxk/m04-1-1-26a.pdf#page=51",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        va_lifc = parameters(period).gov.states.va.dmas.medicaid.lifc
        fl_parent = parameters(period).gov.states.fl.dcf.medicaid.parent
        state = person.household("state_code_str", period)
        state_code = person.household("state_code", period)
        national_limit = p.income_limit[state]
        if va_lifc.in_effect:
            national_limit = where(
                state_code == StateCode.VA,
                person("va_medicaid_lifc_income_limit", period),
                national_limit,
            )
        if fl_parent.in_effect:
            national_limit = where(
                state_code == StateCode.FL,
                person("fl_medicaid_parent_income_limit", period),
                national_limit,
            )
        tx_parent = parameters(period).gov.states.tx.hhs.medicaid.parent
        if tx_parent.in_effect:
            # C-131.2 publishes a one-parent and a two-parent column. The
            # one-parent column applies where an identified adult parent is
            # the household's sole adult and sole identified parent. The
            # two-parent column applies to an adult parent whose established
            # spouse is also an adult parent: the other head or spouse of a
            # joint return, or a cohabiting spouse on a separate return.
            # Handbook A-241.1.1 and 42 CFR 435.603(f)(4) put each such spouse
            # in the other's Medicaid household whether or not they file
            # jointly, and medicaid_household_size counts them that way, so the
            # couple comes from the person's own household rather than from
            # every parent in the home. Other households, such as unmarried
            # parents or a single parent living with another adult, keep the
            # national ratio, which follows the one-parent column; their
            # classification is not inferred from the parent NFC proxy.
            age = person("age", period)
            is_parent = person("is_parent", period)
            minimum_adult_age = tx_parent.verified_subset_minimum_adult_age
            adult_parent = is_parent & (age >= minimum_adult_age)
            only_adult = person.household.sum(age >= minimum_adult_age) == 1
            parents = person.household.sum(is_parent)
            in_tx = state_code == StateCode.TX
            tx_one_parent = in_tx & adult_parent & only_adult & (parents == 1)
            national_limit = where(
                tx_one_parent,
                person("tx_medicaid_parent_income_limit", period),
                national_limit,
            )
            spouse = medicaid_established_spouse_indices(person, period)
            spouse_adult_parent = np.where(spouse >= 0, adult_parent[spouse], False)
            listed_size = (
                person("medicaid_household_size", period)
                >= tx_parent.two_parent_income_limit.min_household_size
            )
            tx_two_parent = in_tx & adult_parent & spouse_adult_parent & listed_size
            national_limit = where(
                tx_two_parent,
                person("tx_medicaid_two_parent_income_limit", period),
                national_limit,
            )
        states = parameters(period).gov.states
        for table_state, agency in DOLLAR_TABLE_AGENCIES.items():
            abbreviation = table_state.name.lower()
            if states[abbreviation][agency].medicaid.parent.in_effect:
                national_limit = where(
                    state_code == table_state,
                    person(f"{abbreviation}_medicaid_parent_income_limit", period),
                    national_limit,
                )
        sd_parent = parameters(period).gov.states.sd.dss.medicaid.parent
        if sd_parent.in_effect:
            national_limit = where(
                state_code == StateCode.SD,
                person("sd_medicaid_parent_income_limit", period),
                national_limit,
            )
        tn_parent = parameters(period).gov.states.tn.tenncare.medicaid.parent
        if tn_parent.in_effect:
            national_limit = where(
                state_code == StateCode.TN,
                person("tn_medicaid_parent_income_limit", period),
                national_limit,
            )
        ut_parent = parameters(period).gov.states.ut.dhhs.medicaid.parent
        if ut_parent.in_effect:
            national_limit = where(
                state_code == StateCode.UT,
                person("ut_medicaid_parent_income_limit", period),
                national_limit,
            )
        ms_parent = parameters(period).gov.states.ms.dom.medicaid.parent
        if ms_parent.in_effect:
            national_limit = where(
                state_code == StateCode.MS,
                person("ms_medicaid_parent_income_limit", period),
                national_limit,
            )
        wy_parent = parameters(period).gov.states.wy.health.medicaid.parent
        if wy_parent.in_effect:
            national_limit = where(
                state_code == StateCode.WY,
                person("wy_medicaid_parent_income_limit", period),
                national_limit,
            )
        return where(
            state_code == StateCode.MO,
            person("mo_mhf_parent_income_limit", period),
            national_limit,
        )
