from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.tanf.income.nv_tanf_gross_earned_income import (
    NVTANFSupportStatus,
    nv_tanf_identified_parent,
    nv_tanf_on_ssi,
)
from policyengine_us.variables.gov.states.nv.dwss.tanf.nv_tanf_standard_unit_size import (
    nv_tanf_is_child,
    nv_tanf_relative_raises_children,
    nv_tanf_reports_no_children,
)


class nv_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-c_140.pdf"
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf
        size = spm_unit("nv_tanf_standard_unit_size", period)
        max_explicit_size = p.max_unit_size

        # For sizes <= 8, use explicit table values
        # For sizes > 8, use base at size 8 + increment per additional person
        base_amount = p.payment_standard.amount[min_(size, max_explicit_size)]
        additional_persons = max_(size - max_explicit_size, 0)
        additional_amount = additional_persons * p.payment_standard.additional_person

        ordinary = base_amount + additional_amount
        if period.start < (2025, 4, 1):
            return ordinary

        # A-332 and C-140 count only the children for a non-parent payee.
        person = spm_unit.members
        relative = nv_tanf_relative_raises_children(person, period, parameters)
        outside = person("nv_tanf_exclude_outside_earnings", period)
        on_ssi = nv_tanf_on_ssi(person, period)
        outside_relative = relative & (
            (
                person("nv_tanf_support_status", period)
                == NVTANFSupportStatus.OUTSIDE_NO_DUTY
            )
            | outside
            | on_ssi
        )
        child = nv_tanf_is_child(person, period, parameters)
        in_case = (
            person("nv_tanf_is_assistance_unit_member", period)
            & person("nv_tanf_meets_immigration_requirement", period)
            & ~outside
            & ~on_ssi
        )
        children = spm_unit.sum(child & in_case).astype(int)
        # A minor parent can also have a support duty.
        parent = nv_tanf_identified_parent(person, period)
        relatives = spm_unit.sum(outside_relative)
        caregivers = on_ssi & nv_tanf_reports_no_children(person, period)
        shared_care = (relatives > 1) & ~spm_unit.any(~child & ~caregivers)
        non_parent_case = (
            ((relatives == 1) | shared_care)
            & ~spm_unit.any(parent | (in_case & ~child & ~outside_relative))
            & (children > 0)
        )
        index = min_(max_(children, 1), max_explicit_size)
        extra = max_(children - max_explicit_size, 0)
        allowance = (
            p.payment_standard.non_parent_amount[index]
            + extra * p.payment_standard.non_parent_additional_person
        )
        return where(non_parent_case, allowance, ordinary)
