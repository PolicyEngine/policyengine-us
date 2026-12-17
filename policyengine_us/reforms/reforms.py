from .congress.s770 import create_s770_section_8_reform
from .congress.delauro import create_american_family_act_with_baby_bonus_reform
from .states.al.hb527 import create_al_hb527_overtime_deduction_reform
from .dc_kccatc import create_dc_kccatc_reform
from .winship import create_eitc_winship_reform
from .dc_tax_threshold_joint_ratio import (
    create_dc_tax_threshold_joint_ratio_reform,
)
from .congress.romney.family_security_act import (
    create_remove_head_of_household_reform,
)
from .cbo.payroll import (
    create_increase_taxable_earnings_for_social_security_reform,
)
from .cbo.head_of_household_child_limit import (
    create_head_of_household_child_limit_reform,
)
from .cbo.itemized_deduction_value_cap import (
    create_itemized_deduction_value_cap_reform,
)
from .ssa.owners_draw import create_owners_draw_reform
from .congress.wyden_smith import create_ctc_expansion_reform
from .biden.budget_2025 import (
    create_medicare_and_investment_tax_increase_reform,
)
from .biden.budget_2025 import create_capital_gains_tax_increase_reform
from .eitc import create_halve_joint_eitc_phase_out_rate_reform
from .eitc import create_streamlined_eitc_reform
from .states.ny.wftc import create_ny_working_families_tax_credit_reform
from .states.ny.a04038 import create_ny_a04038_enhanced_escc_infants_reform
from .states.ny.s9110 import create_ny_s9110_reform
from .states.sc.h3492 import create_sc_h3492_eitc_refundable_reform
from .states.ny.a06774 import create_ny_a06774_enhanced_cdcc_reform
from .states.ny.s04487 import create_ny_s04487_newborn_credit_reform
from .harris.lift.middle_class_tax_credit import (
    create_middle_class_tax_credit_reform,
)
from .harris.rent_relief_act.rent_relief_tax_credit import (
    create_rent_relief_tax_credit_reform,
)
from .congress.tlaib import (
    create_end_child_poverty_act_reform,
)
from .congress.tlaib.economic_dignity_for_all_agenda import (
    create_end_child_poverty_act_reform as create_edaa_end_child_poverty_act_reform,
)
from .congress.tlaib.boost import (
    create_boost_middle_class_tax_credit_reform,
)
from .states.mn.walz import (
    create_mn_walz_hf1938_repeal_reform,
)
from .states.mn.hf4890 import (
    create_mn_hf4890_reform,
)
from .states.oregon.rebate import (
    create_or_rebate_state_tax_exempt_reform,
)
from .congress.romney.family_security_act_2024.ctc import (
    create_family_security_act_2024_ctc_reform,
)
from .congress.romney.family_security_act_2024.eitc import (
    create_family_security_act_2024_eitc_reform,
)
from .treasury.repeal_dependent_exemptions import (
    create_repeal_dependent_exemptions_reform,
)
from .harris.capital_gains import (
    create_harris_capital_gains_reform,
)
from .tax_exempt.tax_exempt_reform import (
    create_tax_exempt_reform,
)
from .state_dependent_exemptions import (
    create_repeal_state_dependent_exemptions_reform,
)
from .ctc import (
    create_ctc_older_child_supplement_reform,
    create_ctc_additional_bracket_reform,
    create_ctc_per_child_phase_in_reform,
    create_ctc_per_child_phase_out_reform,
    create_ctc_minimum_refundable_amount_reform,
    create_ctc_linear_phase_out_reform,
)
from .snap import (
    create_abolish_snap_deductions_reform,
    create_abolish_snap_net_income_test_reform,
)
from .states.dc.property_tax import create_dc_property_tax_credit_reform

from .deductions.salt import (
    create_limit_salt_deduction_to_property_taxes_reform,
)

from .local.nyc.stc.phase_out import (
    create_nyc_school_tax_credit_with_phase_out_reform,
)

from .states.mt.hb268 import (
    create_mt_hb268_reform,
)
from .states.mt.ctc import (
    create_mt_ctc_reform,
)
from .states.ma.tiered_child_and_family_credit import (
    create_ma_tiered_child_and_family_credit_reform,
)
from .states.ma.commonwealth_credit import (
    create_ma_commonwealth_credit_reform,
)
from .states.mt.newborn_credit import (
    create_mt_newborn_credit_reform,
)
from .congress.golden import (
    create_fisc_act_reform,
)
from .crfb import (
    create_tax_employer_social_security_tax_reform,
    create_tax_employer_medicare_tax_reform,
    create_tax_employer_payroll_tax_reform,
)
from .congress.afa import (
    create_afa_other_dependent_credit_reform,
)

from .reconciliation import (
    create_reconciled_ssn_for_llc_and_aoc_reform,
)
from .states.mi.surtax import (
    create_mi_surtax_reform,
)
from .local.ny.mamdani_income_tax import (
    create_nyc_mamdani_income_tax_reform,
)
from .states.ut import (
    create_ut_refundable_eitc_reform,
    create_ut_hb210_reform,
    create_ut_hb210_s2_reform,
    create_ut_ctc_reform,
)
from .additional_tax_bracket import (
    create_additional_tax_bracket_reform,
)
from .congress.hawley.awra import (
    create_american_worker_rebate_act_reform,
)
from .crfb import (
    create_non_refundable_ss_credit_reform,
    create_senior_deduction_extension_reform,
    create_agi_surtax_reform,
)
from .states.ri.ctc.ri_ctc_reform import create_ri_ctc_reform
from .states.ri.exemption.ri_exemption_reform import (
    create_ri_exemption_reform_fn,
)
from .states.ok.dependent_exemption.ok_dependent_exemption_reform import (
    create_ok_dependent_exemption_reform_fn,
)
from .states.vt.dependent_exemption.vt_dependent_exemption_reform import (
    create_vt_dependent_exemption_reform_fn,
)
from .states.vt.fair_share.vt_fair_share_reform import (
    create_vt_fair_share_reform,
)
from .states.mi.dependent_exemption.mi_dependent_exemption_reform import (
    create_mi_dependent_exemption_reform_fn,
)
from .states.ne.dependent_exemption.ne_dependent_exemption_reform import (
    create_ne_dependent_exemption_reform_fn,
)
from .states.wv.dependent_exemption.wv_dependent_exemption_reform import (
    create_wv_dependent_exemption_reform_fn,
)
from .states.wi.dependent_exemption.wi_dependent_exemption_reform import (
    create_wi_dependent_exemption_reform_fn,
)
from .states.hi.dependent_exemption.hi_dependent_exemption_reform import (
    create_hi_dependent_exemption_reform_fn,
)
from .states.ny.dependent_exemption.ny_dependent_exemption_reform import (
    create_ny_dependent_exemption_reform_fn,
)
from .states.il.dependent_exemption.il_dependent_exemption_reform import (
    create_il_dependent_exemption_reform_fn,
)
from .states.ms.dependent_exemption.ms_dependent_exemption_reform import (
    create_ms_dependent_exemption_reform_fn,
)
from .states.nj.dependent_exemption.nj_dependent_exemption_reform import (
    create_nj_dependent_exemption_reform_fn,
)
from .states.sc.dependent_exemption.sc_dependent_exemption_reform import (
    create_sc_dependent_exemption_reform_fn,
)
from .states.ks.dependent_exemption.ks_dependent_exemption_reform import (
    create_ks_dependent_exemption_reform_fn,
)
from .states.ga.dependent_exemption.ga_dependent_exemption_reform import (
    create_ga_dependent_exemption_reform_fn,
)
from .states.mn.dependent_exemption.mn_dependent_exemption_reform import (
    create_mn_dependent_exemption_reform_fn,
)
from .states.al.dependent_exemption.al_dependent_exemption_reform import (
    create_al_dependent_exemption_reform_fn,
)
from .states.ca.dependent_credit.ca_dependent_credit_reform import (
    create_ca_dependent_credit_reform_fn,
)
from .states.ia.dependent_credit.ia_dependent_credit_reform import (
    create_ia_dependent_credit_reform_fn,
)
from .states.az.dependent_credit.az_dependent_credit_reform import (
    create_az_dependent_credit_reform_fn,
    create_az_refundable_dependent_credit_reform_fn,
)
from .states.ma.dependent_exemption.ma_dependent_exemption_reform import (
    create_ma_dependent_exemption_reform_fn,
)
from .states.ut.dependent_exemption.ut_dependent_exemption_reform import (
    create_ut_dependent_exemption_reform_fn,
)
from .states.md.dependent_exemption.md_dependent_exemption_reform import (
    create_md_dependent_exemption_reform_fn,
)
from .states.oh.dependent_exemption.oh_dependent_exemption_reform import (
    create_oh_dependent_exemption_reform_fn,
)
from .states.ar.dependent_credit.ar_dependent_credit_reform import (
    create_ar_dependent_credit_reform_fn,
)
import importlib as _importlib

# Indiana's module dir is `in`, a Python keyword, so it can't be imported with
# a dotted ``from .states.in...`` path; load it dynamically instead.
create_in_dependent_exemption_reform_fn = _importlib.import_module(
    "policyengine_us.reforms.states.in.dependent_exemption."
    "in_dependent_exemption_reform"
).create_in_dependent_exemption_reform_fn
from .states.de.dependent_credit.de_dependent_credit_reform import (
    create_de_dependent_credit_reform_fn,
)
from .states.oregon.dependent_exemption_credit.or_dependent_exemption_credit_reform import (
    create_or_dependent_exemption_credit_reform_fn,
)
from .states.va.dependent_exemption.va_dependent_exemption_reform import (
    create_va_dependent_exemption_reform_fn,
)
from .states.va.hb979.va_hb979_reform import (
    create_va_hb979_reform,
)
from .states.me.ld229 import (
    create_me_ld229_reform,
)
from .states.ct.refundable_ctc import (
    create_ct_refundable_ctc_reform,
)
from .aca import (
    create_aca_ptc_additional_bracket_reform,
    create_aca_ptc_simplified_bracket_reform,
    create_aca_ptc_700_fpl_cliff_reform,
    create_aca_ptc_minimum_premium_reform,
)
from .cdcc import (
    create_cdcc_single_parent_work_requirement_reform,
)
from .states.ky.graduated_income_tax import (
    create_ky_graduated_income_tax_reform,
)
from .states.pa.ctc import (
    create_pa_ctc_flat_amount_reform,
    create_pa_ctc_match_reform,
)
from .states.ct.sb100 import (
    create_ct_sb100_reform,
)
from .states.ct.tax_rebate_2026 import (
    create_ct_tax_rebate_2026_reform,
)
from .states.ct.hb5009 import (
    create_ct_hb5009_reform,
)
from .states.ct.hb5114 import (
    create_ct_hb5114_reform,
)
from .states.tx.rebate import (
    create_tx_rebate_reform,
)
from .congress.watca import (
    create_watca_reform,
)
from .congress.mcdonald_rivet import (
    create_working_parents_tax_relief_act_reform,
)
from .refundable_credit_conversion import (
    create_refundable_credit_conversion_reform,
)


from .states.ca.ab2591 import (
    create_ca_ab2591_reform,
)
from .states.ca.prop3 import (
    create_ca_prop3_reform,
)
from .states.ga.sb520 import (
    create_ga_sb520_reform,
)
from .states.hi.hb2306_cdcc import (
    create_hi_hb2306_cdcc_reform,
)
from .states.nc.eitc import (
    create_nc_eitc_reform,
)
from .states.nc.cdcc import (
    create_nc_cdcc_reform,
)
from .states.mi.ctc import (
    create_mi_ctc_reform,
)
from .states.al.eitc import (
    create_al_eitc_reform,
)
from .states.ar.eitc import (
    create_ar_eitc_reform,
)
from .states.az.eitc import (
    create_az_eitc_reform,
)
from .states.ga.eitc import (
    create_ga_eitc_reform,
)
from .states.id.eitc import (
    create_id_eitc_reform,
)
from .states.id.s1450 import (
    create_id_s1450_reform,
)
from .states.id.ctc import (
    create_id_ctc_reform,
)
from .states.ga.ctc import (
    create_ga_ctc_reform,
)
from .states.il.sb3567 import (
    create_il_sb3567_reform,
)
from .states.ky.eitc import (
    create_ky_eitc_reform,
)
from .states.ms.eitc import (
    create_ms_eitc_reform,
)
from .states.nd.eitc import (
    create_nd_eitc_reform,
)
from .states.wv.eitc import (
    create_wv_eitc_reform,
)
from .states.mo.eitc import (
    create_mo_refundable_eitc_reform,
)
from .states.oh.eitc import (
    create_oh_refundable_eitc_reform,
)
from .states.ut.child_poverty_eitc import (
    create_ut_fully_refundable_eitc_reform,
)
from .states.sc.child_poverty_eitc import (
    create_sc_fully_refundable_eitc_reform,
)
from .states.ok.ctc import (
    create_ok_refundable_ctc_reform,
)
from policyengine_core.reforms import Reform
import warnings


def create_structural_reforms_from_parameters(parameters, period):
    owners_draw = create_owners_draw_reform(parameters, period)
    afa_reform = create_american_family_act_with_baby_bonus_reform(parameters, period)
    winship_reform = create_eitc_winship_reform(parameters, period)
    dc_kccatc_reform = create_dc_kccatc_reform(parameters, period)
    dc_tax_threshold_joint_ratio_reform = create_dc_tax_threshold_joint_ratio_reform(
        parameters, period
    )
    head_of_household_child_limit = create_head_of_household_child_limit_reform(
        parameters, period
    )
    remove_head_of_household = create_remove_head_of_household_reform(
        parameters, period
    )
    increase_taxable_earnings_for_social_security_reform = (
        create_increase_taxable_earnings_for_social_security_reform(parameters, period)
    )
    itemized_deduction_value_cap = create_itemized_deduction_value_cap_reform(
        parameters, period
    )
    medicare_and_investment_tax_increase = (
        create_medicare_and_investment_tax_increase_reform(parameters, period)
    )
    ctc_expansion = create_ctc_expansion_reform(parameters, period)

    capital_gains_tax_increase = create_capital_gains_tax_increase_reform(
        parameters, period
    )
    halve_joint_eitc_phase_out_rate = create_halve_joint_eitc_phase_out_rate_reform(
        parameters, period
    )
    ny_wftc = create_ny_working_families_tax_credit_reform(parameters, period)
    ny_a04038_enhanced_escc_infants = create_ny_a04038_enhanced_escc_infants_reform(
        parameters, period
    )
    ny_s9110 = create_ny_s9110_reform(parameters, period)
    sc_h3492_eitc_refundable = create_sc_h3492_eitc_refundable_reform(
        parameters, period
    )
    ny_a06774_enhanced_cdcc = create_ny_a06774_enhanced_cdcc_reform(parameters, period)
    ny_s04487_newborn_credit = create_ny_s04487_newborn_credit_reform(
        parameters, period
    )

    middle_class_tax_credit = create_middle_class_tax_credit_reform(parameters, period)
    rent_relief_tax_credit = create_rent_relief_tax_credit_reform(parameters, period)
    end_child_poverty_act = create_end_child_poverty_act_reform(parameters, period)
    edaa_end_child_poverty_act = create_edaa_end_child_poverty_act_reform(
        parameters, period
    )
    boost_middle_class_tax_credit = create_boost_middle_class_tax_credit_reform(
        parameters, period
    )
    mn_walz_hf1938 = create_mn_walz_hf1938_repeal_reform(parameters, period)
    mn_hf4890 = create_mn_hf4890_reform(parameters, period)

    or_rebate_state_tax_exempt = create_or_rebate_state_tax_exempt_reform(
        parameters, period
    )
    family_security_act_2024_ctc = create_family_security_act_2024_ctc_reform(
        parameters, period
    )
    family_security_act_2024_eitc = create_family_security_act_2024_eitc_reform(
        parameters, period
    )
    repeal_dependent_exemptions = create_repeal_dependent_exemptions_reform(
        parameters, period
    )
    harris_capital_gains = create_harris_capital_gains_reform(parameters, period)
    tip_income_tax_exempt = create_tax_exempt_reform(parameters, period)
    repeal_state_dependent_exemptions = create_repeal_state_dependent_exemptions_reform(
        parameters, period
    )
    ctc_older_child_supplement = create_ctc_older_child_supplement_reform(
        parameters, period
    )
    abolish_snap_deductions = create_abolish_snap_deductions_reform(parameters, period)
    abolish_snap_net_income_test = create_abolish_snap_net_income_test_reform(
        parameters, period
    )
    dc_property_tax_credit = create_dc_property_tax_credit_reform(parameters, period)
    limit_salt_deduction_to_property_taxes = (
        create_limit_salt_deduction_to_property_taxes_reform(parameters, period)
    )
    nyc_school_tax_credit_with_phase_out = (
        create_nyc_school_tax_credit_with_phase_out_reform(parameters, period)
    )
    mt_hb268 = create_mt_hb268_reform(parameters, period)
    mt_ctc = create_mt_ctc_reform(parameters, period)
    ma_tiered_child_and_family_credit = create_ma_tiered_child_and_family_credit_reform(
        parameters, period
    )
    ma_commonwealth_credit = create_ma_commonwealth_credit_reform(parameters, period)
    mt_newborn_credit = create_mt_newborn_credit_reform(parameters, period)
    fisc_act = create_fisc_act_reform(parameters, period)
    tax_employer_social_security_tax = create_tax_employer_social_security_tax_reform(
        parameters, period
    )
    tax_employer_medicare_tax = create_tax_employer_medicare_tax_reform(
        parameters, period
    )
    tax_employer_payroll_tax = create_tax_employer_payroll_tax_reform(
        parameters, period
    )
    afa_other_dependent_credit = create_afa_other_dependent_credit_reform(
        parameters, period
    )
    non_refundable_ss_credit = create_non_refundable_ss_credit_reform(
        parameters, period
    )
    senior_deduction_extension = create_senior_deduction_extension_reform(
        parameters, period
    )
    agi_surtax = create_agi_surtax_reform(parameters, period)

    reconciled_ssn_for_llc_and_aoc = create_reconciled_ssn_for_llc_and_aoc_reform(
        parameters, period
    )
    ctc_additional_bracket = create_ctc_additional_bracket_reform(parameters, period)
    additional_tax_bracket = create_additional_tax_bracket_reform(parameters, period)
    mi_surtax = create_mi_surtax_reform(parameters, period)

    nyc_mamdani_income_tax = create_nyc_mamdani_income_tax_reform(parameters, period)

    ut_refundable_eitc = create_ut_refundable_eitc_reform(parameters, period)

    ut_hb210 = create_ut_hb210_reform(parameters, period)

    ut_hb210_s2 = create_ut_hb210_s2_reform(parameters, period)

    ut_ctc = create_ut_ctc_reform(parameters, period)

    american_worker_rebate_act = create_american_worker_rebate_act_reform(
        parameters, period
    )
    ctc_per_child_phase_out = create_ctc_per_child_phase_out_reform(parameters, period)
    ctc_per_child_phase_in = create_ctc_per_child_phase_in_reform(parameters, period)
    ctc_minimum_refundable_amount = create_ctc_minimum_refundable_amount_reform(
        parameters, period
    )
    ri_ctc = create_ri_ctc_reform(parameters, period)
    ri_exemption = create_ri_exemption_reform_fn(parameters, period)
    ok_dependent_exemption = create_ok_dependent_exemption_reform_fn(parameters, period)
    vt_dependent_exemption = create_vt_dependent_exemption_reform_fn(parameters, period)
    vt_fair_share = create_vt_fair_share_reform(parameters, period)
    in_dependent_exemption = create_in_dependent_exemption_reform_fn(parameters, period)
    mi_dependent_exemption = create_mi_dependent_exemption_reform_fn(parameters, period)
    ne_dependent_exemption = create_ne_dependent_exemption_reform_fn(parameters, period)
    wv_dependent_exemption = create_wv_dependent_exemption_reform_fn(parameters, period)
    wi_dependent_exemption = create_wi_dependent_exemption_reform_fn(parameters, period)
    hi_dependent_exemption = create_hi_dependent_exemption_reform_fn(parameters, period)
    ny_dependent_exemption = create_ny_dependent_exemption_reform_fn(parameters, period)
    il_dependent_exemption = create_il_dependent_exemption_reform_fn(parameters, period)
    ms_dependent_exemption = create_ms_dependent_exemption_reform_fn(parameters, period)
    nj_dependent_exemption = create_nj_dependent_exemption_reform_fn(parameters, period)
    sc_dependent_exemption = create_sc_dependent_exemption_reform_fn(parameters, period)
    ks_dependent_exemption = create_ks_dependent_exemption_reform_fn(parameters, period)
    ga_dependent_exemption = create_ga_dependent_exemption_reform_fn(parameters, period)
    mn_dependent_exemption = create_mn_dependent_exemption_reform_fn(parameters, period)
    al_dependent_exemption = create_al_dependent_exemption_reform_fn(parameters, period)
    ca_dependent_credit = create_ca_dependent_credit_reform_fn(parameters, period)
    ia_dependent_credit = create_ia_dependent_credit_reform_fn(parameters, period)
    az_dependent_credit = create_az_dependent_credit_reform_fn(parameters, period)
    az_refundable_dependent_credit = create_az_refundable_dependent_credit_reform_fn(
        parameters, period
    )
    ma_dependent_exemption = create_ma_dependent_exemption_reform_fn(parameters, period)
    ut_dependent_exemption = create_ut_dependent_exemption_reform_fn(parameters, period)
    md_dependent_exemption = create_md_dependent_exemption_reform_fn(parameters, period)
    oh_dependent_exemption = create_oh_dependent_exemption_reform_fn(parameters, period)
    ar_dependent_credit = create_ar_dependent_credit_reform_fn(parameters, period)
    de_dependent_credit = create_de_dependent_credit_reform_fn(parameters, period)
    or_dependent_exemption_credit = create_or_dependent_exemption_credit_reform_fn(
        parameters, period
    )
    va_dependent_exemption = create_va_dependent_exemption_reform_fn(parameters, period)
    va_hb979 = create_va_hb979_reform(parameters, period)
    me_ld229 = create_me_ld229_reform(parameters, period)
    ct_refundable_ctc = create_ct_refundable_ctc_reform(parameters, period)
    aca_ptc_additional_bracket = create_aca_ptc_additional_bracket_reform(
        parameters, period
    )
    aca_ptc_simplified_bracket = create_aca_ptc_simplified_bracket_reform(
        parameters, period
    )
    aca_ptc_700_fpl_cliff = create_aca_ptc_700_fpl_cliff_reform(parameters, period)
    aca_ptc_minimum_premium = create_aca_ptc_minimum_premium_reform(parameters, period)
    cdcc_single_parent_work_requirement = (
        create_cdcc_single_parent_work_requirement_reform(parameters, period)
    )
    streamlined_eitc = create_streamlined_eitc_reform(parameters, period)
    ctc_linear_phase_out = create_ctc_linear_phase_out_reform(parameters, period)
    ky_graduated_income_tax = create_ky_graduated_income_tax_reform(parameters, period)
    pa_ctc_flat_amount = create_pa_ctc_flat_amount_reform(parameters, period)
    pa_ctc_match = create_pa_ctc_match_reform(parameters, period)
    ct_sb100 = create_ct_sb100_reform(parameters, period)
    ct_tax_rebate_2026 = create_ct_tax_rebate_2026_reform(parameters, period)
    ct_hb5009 = create_ct_hb5009_reform(parameters, period)
    ct_hb5114 = create_ct_hb5114_reform(parameters, period)
    tx_rebate = create_tx_rebate_reform(parameters, period)
    al_hb527_overtime_deduction = create_al_hb527_overtime_deduction_reform(
        parameters, period
    )
    ca_ab2591 = create_ca_ab2591_reform(parameters, period)
    ca_prop3 = create_ca_prop3_reform(parameters, period)
    ga_sb520 = create_ga_sb520_reform(parameters, period)
    hi_hb2306_cdcc = create_hi_hb2306_cdcc_reform(parameters, period)
    nc_eitc = create_nc_eitc_reform(parameters, period)
    nc_cdcc = create_nc_cdcc_reform(parameters, period)
    mi_ctc = create_mi_ctc_reform(parameters, period)
    watca = create_watca_reform(parameters, period)
    al_eitc = create_al_eitc_reform(parameters, period)
    ar_eitc = create_ar_eitc_reform(parameters, period)
    az_eitc = create_az_eitc_reform(parameters, period)
    ga_eitc = create_ga_eitc_reform(parameters, period)
    id_eitc = create_id_eitc_reform(parameters, period)
    id_s1450 = create_id_s1450_reform(parameters, period)
    id_ctc = create_id_ctc_reform(parameters, period)
    ga_ctc = create_ga_ctc_reform(parameters, period)
    il_sb3567 = create_il_sb3567_reform(parameters, period)
    ky_eitc = create_ky_eitc_reform(parameters, period)
    ms_eitc = create_ms_eitc_reform(parameters, period)
    nd_eitc = create_nd_eitc_reform(parameters, period)
    wv_eitc = create_wv_eitc_reform(parameters, period)
    mo_refundable_eitc = create_mo_refundable_eitc_reform(parameters, period)
    oh_refundable_eitc = create_oh_refundable_eitc_reform(parameters, period)
    ut_fully_refundable_eitc = create_ut_fully_refundable_eitc_reform(
        parameters, period
    )
    sc_fully_refundable_eitc = create_sc_fully_refundable_eitc_reform(
        parameters, period
    )
    ok_refundable_ctc = create_ok_refundable_ctc_reform(parameters, period)
    working_parents_tax_relief_act = create_working_parents_tax_relief_act_reform(
        parameters, period
    )
    refundable_credit_conversion = create_refundable_credit_conversion_reform(
        parameters, period
    )

    s770_section_8 = create_s770_section_8_reform(parameters, period)

    reforms = [
        owners_draw,
        s770_section_8,
        afa_reform,
        winship_reform,
        dc_kccatc_reform,
        dc_tax_threshold_joint_ratio_reform,
        # Listed before remove_head_of_household so the repeal wins when
        # both are in effect.
        head_of_household_child_limit,
        remove_head_of_household,
        increase_taxable_earnings_for_social_security_reform,
        itemized_deduction_value_cap,
        ctc_expansion,
        medicare_and_investment_tax_increase,
        capital_gains_tax_increase,
        halve_joint_eitc_phase_out_rate,
        ny_wftc,
        ny_a04038_enhanced_escc_infants,
        ny_s9110,
        sc_h3492_eitc_refundable,
        ny_a06774_enhanced_cdcc,
        ny_s04487_newborn_credit,
        middle_class_tax_credit,
        rent_relief_tax_credit,
        end_child_poverty_act,
        edaa_end_child_poverty_act,
        boost_middle_class_tax_credit,
        mn_walz_hf1938,
        mn_hf4890,
        or_rebate_state_tax_exempt,
        family_security_act_2024_ctc,
        family_security_act_2024_eitc,
        repeal_dependent_exemptions,
        harris_capital_gains,
        tip_income_tax_exempt,
        repeal_state_dependent_exemptions,
        ctc_older_child_supplement,
        abolish_snap_deductions,
        abolish_snap_net_income_test,
        dc_property_tax_credit,
        limit_salt_deduction_to_property_taxes,
        nyc_school_tax_credit_with_phase_out,
        mt_hb268,
        mt_ctc,
        ma_tiered_child_and_family_credit,
        ma_commonwealth_credit,
        mt_newborn_credit,
        fisc_act,
        tax_employer_social_security_tax,
        tax_employer_medicare_tax,
        tax_employer_payroll_tax,
        afa_other_dependent_credit,
        non_refundable_ss_credit,
        senior_deduction_extension,
        agi_surtax,
        reconciled_ssn_for_llc_and_aoc,
        ctc_additional_bracket,
        mi_surtax,
        nyc_mamdani_income_tax,
        ut_refundable_eitc,
        ut_hb210,
        ut_hb210_s2,
        ut_ctc,
        additional_tax_bracket,
        american_worker_rebate_act,
        ctc_per_child_phase_out,
        ctc_per_child_phase_in,
        ctc_minimum_refundable_amount,
        ri_ctc,
        ri_exemption,
        ok_dependent_exemption,
        vt_dependent_exemption,
        vt_fair_share,
        in_dependent_exemption,
        mi_dependent_exemption,
        ne_dependent_exemption,
        wv_dependent_exemption,
        wi_dependent_exemption,
        hi_dependent_exemption,
        ny_dependent_exemption,
        il_dependent_exemption,
        ms_dependent_exemption,
        nj_dependent_exemption,
        sc_dependent_exemption,
        ks_dependent_exemption,
        ga_dependent_exemption,
        mn_dependent_exemption,
        al_dependent_exemption,
        ca_dependent_credit,
        ia_dependent_credit,
        az_dependent_credit,
        az_refundable_dependent_credit,
        ma_dependent_exemption,
        ut_dependent_exemption,
        md_dependent_exemption,
        oh_dependent_exemption,
        ar_dependent_credit,
        de_dependent_credit,
        or_dependent_exemption_credit,
        va_dependent_exemption,
        va_hb979,
        me_ld229,
        ct_refundable_ctc,
        aca_ptc_additional_bracket,
        aca_ptc_simplified_bracket,
        aca_ptc_700_fpl_cliff,
        aca_ptc_minimum_premium,
        cdcc_single_parent_work_requirement,
        streamlined_eitc,
        ctc_linear_phase_out,
        ky_graduated_income_tax,
        pa_ctc_flat_amount,
        pa_ctc_match,
        ct_hb5009,
        ct_hb5114,
        ct_sb100,
        ct_tax_rebate_2026,
        tx_rebate,
        al_hb527_overtime_deduction,
        ca_ab2591,
        ca_prop3,
        ga_sb520,
        hi_hb2306_cdcc,
        nc_eitc,
        nc_cdcc,
        mi_ctc,
        watca,
        al_eitc,
        ar_eitc,
        az_eitc,
        ga_eitc,
        id_eitc,
        id_s1450,
        id_ctc,
        ga_ctc,
        il_sb3567,
        ky_eitc,
        ms_eitc,
        nd_eitc,
        wv_eitc,
        mo_refundable_eitc,
        oh_refundable_eitc,
        ut_fully_refundable_eitc,
        sc_fully_refundable_eitc,
        ok_refundable_ctc,
        working_parents_tax_relief_act,
        refundable_credit_conversion,
    ]
    reforms = tuple(filter(lambda x: x is not None, reforms))

    class combined_reform(Reform):
        def apply(self):
            for reform in reforms:
                reform.apply(self)

    return combined_reform
