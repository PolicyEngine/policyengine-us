from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._filers import (
    filers_marked_as_dependents,
    minor_spouses_with_joint_amounts,
)


class nm_net_capital_gains_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico net capital gain deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # NMSA 7-2-34(A): the deduction is on the taxpayer's own net capital
        # gain income.
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503882/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcwgEwBKADTJspQhACKiQrgCe0AOSapEQmFwJlqjdt37DIAMp5SAIQ0AlAKIAZZwDUAggDkAws5SpGAARtCk7BISQA",
        # 2019 HB6, section 14: NMSA 7-2-34(B) gives each spouse filing
        # separately one-half of the joint-return deduction, and 7-2-34(D)
        # adopts IRC 1222(11). 7-2-34(A) is on the first page.
        # PDF pages 40-41
        "https://www.nmlegis.gov/Sessions/19%20Regular/final/HB0006.pdf#page=40",
        # 2019 HB6, section 59(A): section 14 applies from tax year 2019.
        "https://www.nmlegis.gov/Sessions/19%20Regular/final/HB0006.pdf#page=105",
        # 2024 HB252, section 8: from 2025 (section 42(B)) subsection (B) keeps
        # the separate-return rule and the same definition is in NMSA
        # 7-2-34(C).
        # PDF pages 29-30
        "https://www.nmlegis.gov/Sessions/24%20Regular/final/HB0252.pdf#page=29",
        # 2023 PIT-ADJ instructions, line 16.
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/90560f4e-0ef0-4e52-a003-878b84f858bb/PITbook2023.pdf#page=53",
        # 2025 PIT-1 instructions: a parent signs "on behalf of the minor
        # child", so a minor files their own return. Line 16 of the PIT-ADJ
        # instructions is on PDF page 50.
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=42",
        # A joint return in the year a spouse died: "you can file a joint
        # return for yourself and your deceased spouse".
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=6",
        "https://www.law.cornell.edu/uscode/text/26/1222#11",
        # Capital gain distributions are long-term capital gains.
        "https://www.law.cornell.edu/uscode/text/26/852#b_3_B",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.deductions.net_capital_gains
        # NMSA 7-2-34(A) (2019 HB6, section 14(A); 2024 HB252, section 8(A))
        # gives the deduction on the taxpayer's net capital gain income, so a
        # dependent's gains and losses, which belong on the dependent's own
        # return, are left out. The model doesn't have the election in
        # 26 USC 1(g)(7) to report a child's capital gain distributions on the
        # parent's return.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        person = tax_unit.members
        # The model marks some filers as dependents, such as a minor who files
        # their own return.
        marked, _ = filers_marked_as_dependents(tax_unit, period, parameters)
        # Beside a marked filer who isn't their spouse, a married adult with a role
        # is that filer's dependent, and so are their gains.
        tax_unit_id = tax_unit.members_entity_id
        claimed_couple = (
            tax_unit.project(tax_unit.any(marked))
            & (person.marital_unit.nb_persons() == 2)
            & (
                person.marital_unit.min(tax_unit_id)
                == person.marital_unit.max(tax_unit_id)
            )
            & ~person.marital_unit.any(marked)
        )
        filer = marked | ~(person("is_tax_unit_dependent", period) | claimed_couple)
        # Capital gain distributions reported without Schedule D are
        # long-term capital gains under IRC 852(b)(3)(B). Form 1099-DIV box 2a
        # is never negative, so a negative entry counts as zero, as it does in
        # adjusted gross income.
        distributions = max_(0, person("non_sch_d_capital_gains", period))
        unit_long_term_gain = tax_unit.sum(
            filer * person("long_term_capital_gains", period)
        ) + tax_unit.sum(filer * distributions)
        unit_short_term_gain = tax_unit.sum(
            filer * person("short_term_capital_gains", period)
        )
        unit_business_gain = tax_unit("nm_business_sale_net_capital_gain", period)
        # NMSA 7-2-34(B) (2019 HB6, section 14(B); 2024 HB252, section 8(B))
        # gives each spouse filing separately one-half of the deduction that
        # would have been allowed on the joint return, so the deduction is
        # computed on the couple's combined gains and losses. Each spouse
        # filing separately heads their own tax unit; reach the other spouse's
        # unit through the marital unit only when it holds exactly two people
        # who each file their own separate return. When a situation omits marital
        # units, tools/marital_units.py pairs the two adults who file the only
        # separate returns in a household. Two spouses under 18 who are entered on
        # one separate return already have their combined gains there.
        separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
        separate_filer = separate_head | (marked & tax_unit.project(separate))
        couple = (
            (person.marital_unit.nb_persons() == 2)
            & (person.marital_unit.sum(separate_filer) == 2)
            & (
                person.marital_unit.min(tax_unit_id)
                != person.marital_unit.max(tax_unit_id)
            )
        )
        # The child income tax credit pairs a spouse under 18 only if both
        # adjusted gross incomes are entered. Otherwise, with a child on either
        # return, the adult spouse's credit isn't the lawful one, so their
        # deduction stays on their own gains there.
        unpaired = ~minor_spouses_with_joint_amounts(tax_unit, period, parameters)
        minor_spouse = person.marital_unit.any(
            separate_filer & ~separate_head & unpaired
        )
        others = person.marital_unit.any(tax_unit.project(tax_unit.nb_persons() > 1))
        couple = couple & ~(separate_head & minor_spouse & others)
        # Only the filer of a separate return can be in such a couple, so
        # each tax unit sums at most one couple member's combined amount.
        pooled = tax_unit.any(couple)
        couple_long_term_gain = tax_unit.sum(
            couple * person.marital_unit.sum(tax_unit.project(unit_long_term_gain))
        )
        couple_short_term_gain = tax_unit.sum(
            couple * person.marital_unit.sum(tax_unit.project(unit_short_term_gain))
        )
        couple_business_gain = tax_unit.sum(
            couple * person.marital_unit.sum(tax_unit.project(unit_business_gain))
        )
        long_term_gain = where(pooled, couple_long_term_gain, unit_long_term_gain)
        short_term_gain = where(pooled, couple_short_term_gain, unit_short_term_gain)
        business_gain = where(pooled, couple_business_gain, unit_business_gain)
        # NMSA 7-2-34 defines "net capital gain" by IRC Section 1222(11): net
        # long-term capital gain less any net short-term capital loss, so
        # short-term gains are excluded. The definition is in subsection (D)
        # for 2019 through 2024 (2019 HB6, sections 14 and 59(A)) and in
        # subsection (C) from 2025 (2024 HB252, sections 8 and 42(B)).
        net_short_term_loss = max_(0, -short_term_gain)
        net_capital_gains = max_(0, long_term_gain - net_short_term_loss)
        uncapped_element = p.uncapped_element_percent * net_capital_gains
        capped_element = p.capped_element.calc(net_capital_gains)
        # From 2025, NMSA 7-2-34(A)(2) limits the percentage option to
        # net gains from business sales allocated or apportioned to New Mexico.
        qualifying_business_gain = max_(0, min_(business_gain, net_capital_gains))
        business_sale_element = p.business_sale_element.calc(qualifying_business_gain)
        joint_return_deduction = max_(
            max_(uncapped_element, business_sale_element), capped_element
        )
        share = where(separate, p.separate_filer_share, 1)
        return share * joint_return_deduction
