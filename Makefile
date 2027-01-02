# Shorthand for the batch runner so each target is easier to read.
# --mode per-subdir = each immediate subdir runs in its own subprocess,
#                     split by reform-combo weight when it exceeds the
#                     batcher's budget (loose yamls get a trailing batch).
#                     New subdirs auto-route, no Makefile edit needed.
# --mode per-file   = each yaml runs in its own subprocess. Used for
#                     microsim-heavy folders where one file per subprocess
#                     is needed to keep peak RAM under the 16 GB runner.
#
# Memory layout (round 2), calibrated against measured Linux per-batch
# peak RSS from CI run 28698452678 on 16 GB ubuntu-latest runners:
# every batch targets <= ~8 GB peak so >= ~7 GB stays free for future
# test growth, and --workers 1 everywhere except the partners target
# (its largest batch measured 2.5 GB, so two-wide stays trivially safe).
BATCH := python policyengine_us/tests/test_batched.py
# CI's Baseline and Contrib jobs set POLICYENGINE_BATCH_WORKERS=2, which
# overrides --workers below: test_batched.py then runs two batch subprocesses
# per runner while its memory allows. Local runs keep the counts given here.
TESTS := policyengine_us/tests
# Run SPM construction/isolation tests in their own process on the SPM
# runner before test_microsim.py. Rest excludes SPM, microsimulation and
# policy/contrib, which all have separate selectors.
REST_SPM_TESTS := $(TESTS)/core/test_spm_policy_family.py \
	$(TESTS)/core/test_spm_simulation_isolation.py \
	$(TESTS)/core/test_spm_system.py
# The remaining Python tests run as one pytest process per group, one after
# another, so each exit releases its heap before the next group starts. As a
# single process they peaked at 15.7 GB RSS on the 16 GB runner, with 1.5M
# major page faults (CI run 37198184683). Four runs on 2026-10-04, such as
# 37202679009, then lost the runner 1,424-1,454 tests into the step, inside
# test_formulas_do_not_write_into_cached_arrays or at the start of
# test_md_poverty_line_credit_invariants: "The runner has received a shutdown
# signal", as test-yaml-reform records for a process past 16 GB.
# Each file runs in the first group whose paths hold it: the listed heavy
# modules, then core/, then policy/, and remaining takes every other file.
# code_health/test_rest_python_groups.py checks that the groups together
# collect each file of the old single process exactly once.
# CI run 38141803955 measured RSS/wall: cached-arrays 3.3 GB/5:26,
# heavy-a 8.1 GB/9:55 (including pending #10058), heavy-b 8.5 GB/7:31,
# core 13.3 GB/11:51, policy 13.9 GB/8:46, remaining 14.4 GB/22:18.
# JUnit measures per-file elapsed time, not memory. The extra boundaries
# below isolate retained full models and target <= ~10 GB per process;
# verify those estimates against each group's GNU time report in CI.
# heavy-a also holds capital_gains_mtr_measurement (#10058): 396 s of
# reformed household simulations in run 40045994536, with heavy-a at
# 8.1 GiB/11:16.
# SSI resource deeming retains a reformed system at import and builds another
# in its grid fixture. Core reached 13.3 GB in CI run 38141803955 after this
# and three smaller modules arrived; isolate SSI rather than filling heavy-a
# (8.1 GB including the pending capital-gains MTR change).
# CI does not run this target. tests/rest_python_shards.py reads these groups
# from its dry run and spreads their files over parallel runners by recent
# CI times, splitting a long group into chunks. A process still runs files
# of one group only, in this order, so none holds more than its group here.
REST_PYTHON_GROUPS := cached-arrays heavy-a heavy-b core-heavy ss-calculator-engine ss-calculator-differential ss-history-engine ss-history-differential social-security-inputs ltss-batch4-a ltss-batch4-b ltss-batch6-a ltss-batch6-b ltss-batch7 ltss-batch8-a ltss-batch8-b ltss-batches per-capita-uprating repealed-deductions core policy-parameters policy reform-benefit-lists refundable-credits-denied remaining-heavy state-eitc-itin remaining
REST_CACHED_ARRAY_TESTS := $(TESTS)/test_formulas_do_not_write_into_cached_arrays.py
REST_HEAVY_A_TESTS := $(TESTS)/test_md_poverty_line_credit_invariants.py \
	$(TESTS)/core/test_ald_determinism.py \
	$(TESTS)/core/test_dependent_net_investment_income_invariants.py \
	$(TESTS)/core/test_ssi_state_supplement_medicaid_dependency.py \
	$(TESTS)/core/test_capital_gains_mtr_measurement.py
REST_HEAVY_B_TESTS := $(TESTS)/core/test_marginal_tax_rate_coverage.py \
	$(TESTS)/core/test_multi_year_simulation.py \
	$(TESTS)/core/test_behavioral_response_measurements.py \
	$(TESTS)/core/test_dependent_losses_agi_invariants.py
# SSI runs before the federal-credit fixture and NY/AL pinned-system cache
# are built. Pins have three bounded entries; keep them apart from the NIIT,
# CTC and Medicaid systems below, which stay resident after their files end.
REST_CORE_HEAVY_TESTS := $(TESTS)/core/test_ssi_resource_deeming_invariants.py \
	$(TESTS)/test_federal_credit_limit_order.py \
	$(TESTS)/test_pinned_branch_credit_dependents.py \
	$(TESTS)/test_pinned_tbs_sharing.py
# Run supplied-record calculator API checks without a national dataset.
# Release retained reform trees between the calculator and history groups.
# Local macOS/Python 3.13.9, four numeric threads: peak RSS 2.98 GiB
# through 13 cases before the 1,800-second cap; the previous complete
# 18-case run recorded 3.06 GiB. CI reports the complete 20-case process.
REST_SS_CALCULATOR_ENGINE_TESTS := $(TESTS)/unit/test_ss_calculator_engine.py
# Compare calculator-off models and generated reported amounts together;
# exclude both files from core through REST_LISTED_TESTS.
REST_SS_CALCULATOR_DIFFERENTIAL_TESTS := $(TESTS)/unit/test_ss_calculator_differential.py \
	$(TESTS)/core/test_ss_calculator_reference_invariants.py
# History ingress/dated-policy and optional-route differential checks retain
# reform trees. Keep each file in its own process on the existing Rest shards.
# Local elapsed time and memory measurements are recorded in the PR.
REST_SS_HISTORY_ENGINE_TESTS := $(TESTS)/unit/test_ss_history_engine.py
REST_SS_HISTORY_DIFFERENTIAL_TESTS := $(TESTS)/unit/test_ss_history_differential.py
# Synthetic household input/branch checks load no national dataset. Keep their
# retained reform systems in a separate process rather than growing core's heap.
# Local 4 GiB-capped run peaked at 2.385 GiB before its 1800s loaded-host cap;
# CI run 40318424511 passed all 126 cases in 312.62s (6:20 process wall).
REST_SOCIAL_SECURITY_INPUT_TESTS := $(TESTS)/core/test_social_security_inputs.py
# Two-household H5 ingress and neutral-hook comparisons retain a reform tree.
# Isolate this file in the existing input target; no national dataset is loaded.
REST_SOCIAL_SECURITY_PIA_RATIO_INPUT_TESTS := $(TESTS)/core/test_ss_pia_ratio_inputs.py
# These three parameter modules construct full reform trees; one also loads
# a default Microsimulation only to read parameters. Release their heap before
# the remaining policy tests, rather than stacking both in the 13.9 GB group.
REST_POLICY_PARAMETER_TESTS := $(TESTS)/policy/baseline/parameters
# test_reform_benefit_lists.py builds a full system for each of four reforms,
# one at a time. Local macOS run on a loaded host: 21 passed in 23.5 minutes
# with 5.7 GiB peak RSS. Its own process keeps that heap apart from the systems
# remaining-heavy retains (10.5 GiB peak RSS in release run 42082143005).
REST_REFORM_BENEFIT_LIST_TESTS := $(TESTS)/test_reform_benefit_lists.py
# test_refundable_credits_denied_in_reforms.py builds a full system for each
# reform that rewrites the refundable total. Alone it takes 134 s and peaks at
# 2.7 GB on a GitHub runner. In CI run 51313245730 one of those builds took four
# minutes partway through a remaining chunk, and the next lost the runner, twice.
REST_REFUNDABLE_CREDITS_DENIED_TESTS := $(TESTS)/test_refundable_credits_denied_in_reforms.py
# The first five files retain four independent full systems (the two CTC
# files share one). The last two use transient TX simulations and balance
# elapsed time without warming the NY/AL pinned-system cache.
REST_REMAINING_HEAVY_TESTS := $(TESTS)/test_niit_section_911_magi.py \
	$(TESTS)/test_ctc_foreign_earned_income_exclusion.py \
	$(TESTS)/test_ctc_foreign_earned_income_exclusion_property.py \
	$(TESTS)/unit/test_medicaid_abd_ssi_rate_standard_properties.py \
	$(TESTS)/test_spm_child_care_subsidy_invariants.py \
	$(TESTS)/test_capital_gain_distributions_loss_limit.py \
	$(TESTS)/test_schedule_d_filer_net_capital_gain.py
# The Maryland and Maine 32(m) waiver tests simulate under eight reforms (six
# EITC reforms, labor-supply responses and the education-credit SSN rule).
# Local macOS/Python 3.14, four numeric threads, each file in its own
# process: test_state_eitc_itin.py peaks at 7.6 GiB RSS (1.6 of it from the
# labor-supply test) in 347 s, test_state_eitc_itin_property.py at 4.9 GiB in
# 190 s. test_state_eitc_itin_inputs.py shares their households and runs current
# law only, at 1.1 GiB in 22 s (Python 3.13).
REST_STATE_EITC_ITIN_TESTS := $(TESTS)/test_state_eitc_itin.py \
	$(TESTS)/test_state_eitc_itin_inputs.py \
	$(TESTS)/test_state_eitc_itin_property.py
# Isolate per-batch Medicaid LTSS invariant suites in their own processes so
# their reformed systems do not stack onto core-1's heap or runtime budget.
# Batches 4, 6 and 7 moved out of test_medicaid_ltss_financial_invariants.py
# once it reached 63 minutes, longer than one shard can safely run.
REST_LTSS_BATCH4_A_TESTS := $(TESTS)/core/test_medicaid_ltss_batch4_a_invariants.py
REST_LTSS_BATCH4_B_TESTS := $(TESTS)/core/test_medicaid_ltss_batch4_b_invariants.py
REST_LTSS_BATCH6_A_TESTS := $(TESTS)/core/test_medicaid_ltss_batch6_a_invariants.py
REST_LTSS_BATCH6_B_TESTS := $(TESTS)/core/test_medicaid_ltss_batch6_b_invariants.py
REST_LTSS_BATCH7_TESTS := $(TESTS)/core/test_medicaid_ltss_batch7_invariants.py
REST_LTSS_BATCH8_A_TESTS := $(TESTS)/core/test_medicaid_ltss_batch8_a_invariants.py
REST_LTSS_BATCH8_B_TESTS := $(TESTS)/core/test_medicaid_ltss_batch8_b_invariants.py
REST_LTSS_BATCH_TESTS := $(TESTS)/core/test_medicaid_ltss_batch9_invariants.py
# test_per_capita_uprating.py builds and retains many reformed systems and
# parameter-tree clones. Local macOS runs of the file alone peaked at 6.2 GB
# RSS in 26-29 minutes on a loaded host. In CI run 48378426555 the shard whose
# core chunk held it lost its runner after 86 minutes against a 26-minute
# plan. Its own process keeps that heap apart from the other core files'.
REST_PER_CAPITA_UPRATING_TESTS := $(TESTS)/core/test_per_capita_uprating.py
# test_repealed_above_the_line_deductions.py builds a reformed system in a module
# fixture. Alone it takes 24 s on a GitHub runner. In CI run 51311713846 that
# build ran for 14 minutes partway through a core chunk and lost the runner, twice.
REST_REPEALED_DEDUCTIONS_TESTS := $(TESTS)/core/test_repealed_above_the_line_deductions.py
REST_LISTED_TESTS := $(REST_CACHED_ARRAY_TESTS) $(REST_HEAVY_A_TESTS) $(REST_HEAVY_B_TESTS) \
	$(REST_CORE_HEAVY_TESTS) $(REST_SS_CALCULATOR_ENGINE_TESTS) $(REST_SS_CALCULATOR_DIFFERENTIAL_TESTS) \
	$(REST_SS_HISTORY_ENGINE_TESTS) $(REST_SS_HISTORY_DIFFERENTIAL_TESTS) \
	$(REST_SOCIAL_SECURITY_INPUT_TESTS) $(REST_SOCIAL_SECURITY_PIA_RATIO_INPUT_TESTS) \
	$(REST_LTSS_BATCH4_A_TESTS) $(REST_LTSS_BATCH4_B_TESTS) $(REST_LTSS_BATCH6_A_TESTS) \
	$(REST_LTSS_BATCH6_B_TESTS) $(REST_LTSS_BATCH7_TESTS) \
	$(REST_LTSS_BATCH8_A_TESTS) $(REST_LTSS_BATCH8_B_TESTS) $(REST_LTSS_BATCH_TESTS) \
	$(REST_PER_CAPITA_UPRATING_TESTS) $(REST_REPEALED_DEDUCTIONS_TESTS) \
	$(REST_POLICY_PARAMETER_TESTS) $(REST_REFORM_BENEFIT_LIST_TESTS) \
	$(REST_REFUNDABLE_CREDITS_DENIED_TESTS) $(REST_REMAINING_HEAVY_TESTS) \
	$(REST_STATE_EITC_ITIN_TESTS)
REST_IGNORES := $(addprefix --ignore=,$(TESTS)/policy/contrib $(TESTS)/microsimulation $(REST_SPM_TESTS))
# $(call rest_pytest,<group>,<paths>,<more paths to ignore>) is the pytest
# command for one group. With REST_REPORT_DIR set, each group writes its own
# JUnit XML and GNU time report there: rest-python-<group>.xml and
# rest-python-<group>-resources.txt; rest_python_shards.py names the groups
# from these files. Unset, it is plain pytest, since macOS /usr/bin/time has
# no -v.
rest_pytest = $(strip $(if $(REST_REPORT_DIR),/usr/bin/time -v -o $(REST_REPORT_DIR)/rest-python-$(1)-resources.txt) \
	pytest $(2) --maxfail=0 $(REST_IGNORES) $(addprefix --ignore=,$(3)) \
	$(if $(REST_REPORT_DIR),--junitxml=$(REST_REPORT_DIR)/rest-python-$(1).xml))

all: build
format:
	uv run ruff format .
	uv run ruff check .
install:
	pip install -e .[dev]
# Run every target serially, whatever -j says: several YAML suites resident
# at once is the memory blow-up `make test` exists to prevent. GNU make 3.81
# (macOS) supports only this whole-file form. CI calls single targets.
.NOTPARALLEL:

# Full local suite: the same suites CI runs, one bounded subprocess at a time.
# Never hand the whole policy tree, or a long file list, to one
# `policyengine-core test` process: a 1,500-file baseline run reached 118 GB
# on a 128 GB Mac on 2026-10-02 (see CONTRIBUTING.md, "Memory").
test: test-other-python-spm test-other-python-rest test-microsimulation test-policy-contrib-python test-yaml
# Every YAML suite in .github/workflows/pr.yaml, in sequence. .NOTPARALLEL
# below keeps Make to one prerequisite at a time even under `make -j` or a
# -j in MAKEFLAGS, and each target already runs --workers 1 (partners runs
# two small batches at once), so at most one large batch is resident.
# test_make_test_matches_ci.py keeps this list in step with CI. List each
# suite here, not CI's pairs of them, so that a suite missing from a pair shows.
test-yaml: test-yaml-no-structural-states \
	test-yaml-no-structural-other-irs \
	test-yaml-no-structural-other-household \
	test-yaml-no-structural-other-ssa-usda \
	test-yaml-no-structural-other-rest-a \
	test-yaml-no-structural-other-rest-b \
	test-yaml-contrib-hhs \
	test-yaml-reform \
	test-yaml-no-structural-other-partners \
	test-yaml-structural-heavy-shard-1 \
	test-yaml-structural-heavy-shard-2 \
	test-yaml-structural-heavy-shard-3 \
	test-yaml-structural-heavy-shard-4 \
	test-yaml-structural-other \
	test-yaml-structural-other-shard-2a \
	test-yaml-structural-other-shard-2b \
	test-yaml-structural-other-shard-3 \
	test-yaml-structural-congress \
	test-yaml-structural-refundable \
	test-yaml-variables
test-yaml-structural:
	$(BATCH) $(TESTS)/policy/contrib --exclude states
test-yaml-structural-heavy:
	$(BATCH) $(TESTS)/policy/contrib/states --batches 1
# Contrib states: 4 shards, one batch at a time. test_batched.py packs each
# state's files into batches capped by reform-combo weight (each distinct
# reform combo pins ~1.45 GB in policyengine-core's never-evicted cache),
# so every subprocess stays under ~9 GB predicted peak no matter how many
# reform test files a state accumulates. --workers 1 keeps only one such
# peak resident.
test-yaml-structural-heavy-shard-1:
	$(BATCH) $(TESTS)/policy/contrib/states --batches 1 --shard 1/4 --workers 1
test-yaml-structural-heavy-shard-2:
	$(BATCH) $(TESTS)/policy/contrib/states --batches 1 --shard 2/4 --workers 1
test-yaml-structural-heavy-shard-3:
	$(BATCH) $(TESTS)/policy/contrib/states --batches 1 --shard 3/4 --workers 1
test-yaml-structural-heavy-shard-4:
	$(BATCH) $(TESTS)/policy/contrib/states --batches 1 --shard 4/4 --workers 1
# December medians: other-3 took 44 minutes, with the refundable credit files
# that pair 4 has now, and other-1 took 31.
# Leave SSA and other-1 separate. Pair each shorter route with a state
# shard. Keep going after either target fails and propagate the failure.
test-yaml-structural-pair-1:
	$(MAKE) --no-print-directory -k test-yaml-structural-heavy-shard-1 test-yaml-structural-other-shard-2a
test-yaml-structural-pair-2:
	$(MAKE) --no-print-directory -k test-yaml-structural-heavy-shard-2 test-yaml-structural-other-shard-2b
test-yaml-structural-pair-3:
	$(MAKE) --no-print-directory -k test-yaml-structural-heavy-shard-3 test-yaml-structural-congress
test-yaml-structural-pair-4:
	$(MAKE) --no-print-directory -k test-yaml-structural-heavy-shard-4 test-yaml-structural-refundable
test-yaml-structural-other:
	# Per-subdir so every remaining contrib folder runs in its own subprocess,
	# instead of stacking ~20 light files into one ~13-min catch-all batch that
	# risked the 30-min per-batch timeout on slow runners. SSA runs per-file in
	# shard 3 because its reform combinations retain large model copies.
	$(BATCH) $(TESTS)/policy/contrib --exclude states,ctc,ubi_center,federal,harris,treasury,crfb,congress,refundable_credit_conversion,ssa --mode per-subdir --workers 1
test-yaml-structural-other-shard-2a:
	# ctc is microsim-heavy: per-file isolation frees each ~5 GB peak between
	# files, and --workers 1 keeps only one peak resident at a time.
	$(BATCH) $(TESTS)/policy/contrib/ctc --mode per-file --workers 1
	$(BATCH) $(TESTS)/policy/contrib/ubi_center --batches 1
	$(BATCH) $(TESTS)/policy/contrib/federal --batches 1
test-yaml-structural-other-shard-2b:
	# crfb runs per-file: tax_employer_payroll_tax_percentage peaked 9.6 GB as
	# a single file on CI run 28698452678 and is now split into two ~3-case
	# files so each subprocess stays <= ~5 GB; --workers 1 keeps one peak
	# resident at a time.
	$(BATCH) $(TESTS)/policy/contrib/crfb --mode per-file --workers 1
	$(BATCH) $(TESTS)/policy/contrib/harris --batches 1
	$(BATCH) $(TESTS)/policy/contrib/treasury --batches 1
test-yaml-structural-refundable:
	# refundable_credit_conversion force-applies a reform per case; each distinct
	# gov.contrib.* combination clones the full tax-benefit system (~5 GB peak/
	# file). Per-file isolation frees each peak between files; --workers 1 keeps
	# one peak resident at a time.
	$(BATCH) $(TESTS)/policy/contrib/refundable_credit_conversion --mode per-file --workers 1
test-yaml-structural-other-shard-3:
	# SSA's COLA file measured about 11 GB locally. Override CI's worker setting
	# as well as the CLI default so each file exits before the next one starts.
	# SSA moved here from shard 1, which also runs the contrib Python tests:
	# with 12 files it took 27 min there, and the shard hit CI's 60-min timeout
	# (release run 41123038987).
	POLICYENGINE_BATCH_WORKERS=1 $(BATCH) $(TESTS)/policy/contrib/ssa --mode per-file --workers 1
test-yaml-structural-congress:
	# One subprocess per congress proposal, split when a proposal's reform
	# combos exceed the batcher's budget; new proposals auto-route.
	# --workers 1: congress OOM'd two-wide on CI run 28698452678 — the
	# romney batch alone peaked 7.1 GB.
	$(BATCH) $(TESTS)/policy/contrib/congress --mode per-subdir --workers 1
test-yaml-variables:
	$(BATCH) $(TESTS)/variables --batches 1
test-yaml-no-structural-states:
	# Release model/parameter caches between states. The former NY/OH/OK
	# group peaked at 15.1 GB; keep one subprocess at a time here. CI's five
	# runners run up to two while memory allows (POLICYENGINE_BATCH_WORKERS).
	# Root-level state tests remain included.
	$(BATCH) $(TESTS)/policy/baseline/gov/states --mode per-subdir --workers 1
test-yaml-no-structural-other:
	$(BATCH) $(TESTS)/policy/baseline --batches 2 --exclude states
	$(BATCH) $(TESTS)/policy/baseline/household --batches 1
	$(BATCH) $(TESTS)/policy/baseline/contrib --batches 1
	$(BATCH) $(TESTS)/policy/reform --mode per-file
test-yaml-no-structural-other-irs:
	# One subprocess per irs subfolder + trailing batch for loose yamls.
	# --workers 1: the irs/tax batch alone peaked 7.6 GB on CI run
	# 28698452678 — co-scheduling a second batch leaves no headroom.
	$(BATCH) $(TESTS)/policy/baseline/gov/irs --mode per-subdir --workers 1
test-yaml-no-structural-other-household:
	# 4 batches (was 2), --workers 1: a 2-batch half of this folder (incl.
	# the weights/MTR files) peaked 11.8 GB on CI run 28698452678, and by
	# October 2026 the last quarter batch reached 15.1 GB. test_batched.py's
	# memory budget now continues a batch in a fresh subprocess past ~8 GB.
	$(BATCH) $(TESTS)/policy/baseline/household --batches 4 --workers 1
test-yaml-no-structural-other-contrib:
	# ubi_center is microsim-heavy → per-file, one ~4 GB peak at a time.
	$(BATCH) $(TESTS)/policy/baseline/contrib/ubi_center --mode per-file --workers 1
	# Other baseline/contrib subdirs (trump + any future folder) auto-fan out.
	# Tests that apply a structural reform belong under policy/contrib, where
	# the selective runner maps reform changes and the structural shards run them.
	$(BATCH) $(TESTS)/policy/baseline/contrib --exclude ubi_center --mode per-subdir --workers 1
test-yaml-reform:
	# Reforms are force-applied and deepcopy the full parameter tree
	# (~5.5 GB peak/file for ctc_linear_phase_out and winship, measured).
	# Running all files in one subprocess stacks past the 16 GB runner cap
	# → "runner received a shutdown signal". One batch per file frees each
	# peak between files; --workers 1 keeps a single peak resident (even an
	# ~8 GB file runs solo with ~8 GB spare); new reform files auto-route.
	$(BATCH) $(TESTS)/policy/reform --mode per-file --workers 1
test-yaml-no-structural-other-hhs:
	# hhs rides along with the baseline-contrib runner. As one process it
	# peaked at 15.1 GB (CI run 38656284185); test_batched.py's memory budget
	# continues it in a fresh subprocess past ~8 GB. Eight batches (was 4):
	# on December 29, 2026 the second quarter, Medicaid eligibility, took
	# 1,100 s on a fast runner and passed test_batched.py's 1,800 s limit for
	# one batch on slower ones (CI jobs 162449104868 and 162487750266).
	$(BATCH) $(TESTS)/policy/baseline/gov/hhs --batches 8
# baseline contrib + gov/hhs share one CI runner. policy/reform no longer
# rides along: its per-file peaks (~5.5-8 GB) plus this pair filled a job
# past the safety margin, so reform gets its own runner.
test-yaml-contrib-hhs: test-yaml-no-structural-other-contrib test-yaml-no-structural-other-hhs
test-yaml-no-structural-other-ssa:
	# revenue is heavy enough to need its own 2-batch split. --workers 1:
	# revenue batch 1 peaked 8.5 GB on CI run 28698452678, so it must run
	# solo; other ssa subfolders auto-fan one at a time.
	$(BATCH) $(TESTS)/policy/baseline/gov/ssa/revenue --batches 2 --workers 1
	$(BATCH) $(TESTS)/policy/baseline/gov/ssa --exclude revenue --mode per-subdir --workers 1
test-yaml-no-structural-other-usda:
	# The single USDA process peaked at 14.9 GB in CI before a later run
	# shut down in WIC. Release accumulated model and parameter caches
	# between eight sequential YAML batches on the same runner. USDA Python
	# tests stay in test-other-python-rest's policy group, which CI spreads
	# over the planned Rest Python shards.
	$(BATCH) $(TESTS)/policy/baseline/gov/usda --batches 8 --workers 1
test-yaml-no-structural-other-ssa-usda: test-yaml-no-structural-other-ssa test-yaml-no-structural-other-usda
# Share one CI runner and run both suites even if the first fails.
test-yaml-no-structural-other-rest:
	$(MAKE) --no-print-directory -k test-yaml-no-structural-other-rest-a test-yaml-no-structural-other-rest-b
test-yaml-no-structural-other-rest-a:
	# First half of the old "rest" job: four independent folders, one
	# single-batch subprocess each (local/aca/fcc/hud measured <= ~5 GB
	# per batch on CI run 28698452678).
	$(BATCH) $(TESTS)/policy/baseline/gov/local --batches 1
	$(BATCH) $(TESTS)/policy/baseline/gov/aca --batches 1
	$(BATCH) $(TESTS)/policy/baseline/gov/fcc --batches 1
	$(BATCH) $(TESTS)/policy/baseline/gov/hud --batches 1
test-yaml-no-structural-other-rest-b:
	# gov/simulation's 5 files together peaked 12.1 GB on CI run
	# 28698452678 — per-file frees each peak between files.
	$(BATCH) $(TESTS)/policy/baseline/gov/simulation --mode per-file --workers 1
	# All remaining gov/ subdirs (cbo, doe, ed, tax, territories) + any new
	# ones auto-route here, one subprocess each (<= ~5 GB measured); loose
	# gov/*.yaml files get the trailing per-subdir batch.
	$(BATCH) $(TESTS)/policy/baseline/gov --exclude states,irs,ssa,usda,hhs,local,aca,fcc,hud,simulation --mode per-subdir --workers 1
	# calcfunctions, income, parameters + any new top-level baseline/ folder
	# are all light (<2.3 GB peak) — group them into one subprocess instead
	# of paying the ~33s interpreter+system-build startup per folder.
	$(BATCH) $(TESTS)/policy/baseline --exclude gov,household,contrib,partners --batches 1
test-yaml-no-structural-other-partners:
	# Customer/API partner fixtures mirrored from policyengine-household-api.
	# analytics_coverage/edge_cases is ~90% of this job's time as a single
	# batch — fan it out per topic/state folder and run two at a time. Only
	# the invocations change here; partner files themselves are untouched.
	$(BATCH) $(TESTS)/policy/baseline/partners/analytics_coverage/edge_cases/federal --mode per-subdir --workers 2
	$(BATCH) $(TESTS)/policy/baseline/partners/analytics_coverage/edge_cases/state --mode per-subdir --workers 2
	# Safety net: anything added directly under edge_cases/ besides federal
	# and state (currently produces zero batches).
	$(BATCH) $(TESTS)/policy/baseline/partners/analytics_coverage/edge_cases --exclude federal,state --batches 1
	# signatures + anything new under analytics_coverage/ as one batch.
	$(BATCH) $(TESTS)/policy/baseline/partners/analytics_coverage --exclude edge_cases --batches 1
	# amplifi + impactica + my_friend_ben (+ any new partner) in one light batch.
	$(BATCH) $(TESTS)/policy/baseline/partners --exclude analytics_coverage --batches 1
# The old single-process test-other run was OOM-killed at ~94% on CI run
# 28698452678: cumulative RSS from the python tests plus the
# microsimulation suite in one pytest process exceeded the 16 GB runner.
# Separate pytest processes release their heaps between suites.
test-other-python:
	pytest policyengine_us/tests/ --maxfail=0 --ignore=$(TESTS)/policy/contrib --ignore=$(TESTS)/microsimulation
test-other-python-spm:
	pytest $(REST_SPM_TESTS) --maxfail=0
# Every group runs even after one fails; the target fails if any group did.
test-other-python-rest:
	@failed=""; for group in $(REST_PYTHON_GROUPS); do \
		echo "=== Rest Python group: $$group ==="; \
		$(MAKE) --no-print-directory test-other-python-rest-$$group || failed="$$failed $$group"; \
	done; \
	if [ -n "$$failed" ]; then echo "Failed Rest Python groups:$$failed"; exit 1; fi
test-other-python-rest-cached-arrays:
	$(call rest_pytest,cached-arrays,$(REST_CACHED_ARRAY_TESTS))
test-other-python-rest-heavy-a:
	$(call rest_pytest,heavy-a,$(REST_HEAVY_A_TESTS))
test-other-python-rest-heavy-b:
	$(call rest_pytest,heavy-b,$(REST_HEAVY_B_TESTS))
test-other-python-rest-core-heavy:
	$(call rest_pytest,core-heavy,$(REST_CORE_HEAVY_TESTS))
test-other-python-rest-ss-calculator-engine:
	$(call rest_pytest,ss-calculator-engine,$(REST_SS_CALCULATOR_ENGINE_TESTS))
test-other-python-rest-ss-calculator-differential:
	$(call rest_pytest,ss-calculator-differential,$(REST_SS_CALCULATOR_DIFFERENTIAL_TESTS))
test-other-python-rest-ss-history-engine:
	$(call rest_pytest,ss-history-engine,$(REST_SS_HISTORY_ENGINE_TESTS))
test-other-python-rest-ss-history-differential:
	$(call rest_pytest,ss-history-differential,$(REST_SS_HISTORY_DIFFERENTIAL_TESTS))
test-other-python-rest-social-security-inputs:
	@failed=""; for group in compatibility pia-ratio; do \
		$(MAKE) --no-print-directory test-other-python-rest-social-security-inputs-$$group || failed="$$failed $$group"; \
	done; \
	if [ -n "$$failed" ]; then echo "Failed Social Security input groups:$$failed"; exit 1; fi
test-other-python-rest-social-security-inputs-compatibility:
	$(call rest_pytest,social-security-inputs,$(REST_SOCIAL_SECURITY_INPUT_TESTS))
test-other-python-rest-social-security-inputs-pia-ratio:
	$(call rest_pytest,social-security-pia-ratio-inputs,$(REST_SOCIAL_SECURITY_PIA_RATIO_INPUT_TESTS))
test-other-python-rest-ltss-batch4-a:
	$(call rest_pytest,ltss-batch4-a,$(REST_LTSS_BATCH4_A_TESTS))
test-other-python-rest-ltss-batch4-b:
	$(call rest_pytest,ltss-batch4-b,$(REST_LTSS_BATCH4_B_TESTS))
test-other-python-rest-ltss-batch6-a:
	$(call rest_pytest,ltss-batch6-a,$(REST_LTSS_BATCH6_A_TESTS))
test-other-python-rest-ltss-batch6-b:
	$(call rest_pytest,ltss-batch6-b,$(REST_LTSS_BATCH6_B_TESTS))
test-other-python-rest-ltss-batch7:
	$(call rest_pytest,ltss-batch7,$(REST_LTSS_BATCH7_TESTS))
test-other-python-rest-ltss-batch8-a:
	$(call rest_pytest,ltss-batch8-a,$(REST_LTSS_BATCH8_A_TESTS))
test-other-python-rest-ltss-batch8-b:
	$(call rest_pytest,ltss-batch8-b,$(REST_LTSS_BATCH8_B_TESTS))
test-other-python-rest-ltss-batches:
	$(call rest_pytest,ltss-batches,$(REST_LTSS_BATCH_TESTS))
test-other-python-rest-per-capita-uprating:
	$(call rest_pytest,per-capita-uprating,$(REST_PER_CAPITA_UPRATING_TESTS))
test-other-python-rest-repealed-deductions:
	$(call rest_pytest,repealed-deductions,$(REST_REPEALED_DEDUCTIONS_TESTS))
test-other-python-rest-core:
	$(call rest_pytest,core,$(TESTS)/core,$(REST_LISTED_TESTS))
test-other-python-rest-policy-parameters:
	$(call rest_pytest,policy-parameters,$(REST_POLICY_PARAMETER_TESTS))
test-other-python-rest-policy:
	$(call rest_pytest,policy,$(TESTS)/policy,$(REST_LISTED_TESTS))
test-other-python-rest-reform-benefit-lists:
	$(call rest_pytest,reform-benefit-lists,$(REST_REFORM_BENEFIT_LIST_TESTS))
test-other-python-rest-refundable-credits-denied:
	$(call rest_pytest,refundable-credits-denied,$(REST_REFUNDABLE_CREDITS_DENIED_TESTS))
test-other-python-rest-remaining-heavy:
	$(call rest_pytest,remaining-heavy,$(REST_REMAINING_HEAVY_TESTS))
test-other-python-rest-state-eitc-itin:
	$(call rest_pytest,state-eitc-itin,$(REST_STATE_EITC_ITIN_TESTS))
test-other-python-rest-remaining:
	$(call rest_pytest,remaining,$(TESTS)/,$(REST_LISTED_TESTS) $(TESTS)/core $(TESTS)/policy)
# Local callers still get the entire directory. CI pairs the expensive
# population probe with SPM, in separate serial processes and JUnit files.
test-microsimulation:
	$(MAKE) --no-print-directory -k test-microsimulation-compatibility test-dataset
test-spm-and-dataset:
	$(MAKE) --no-print-directory -k test-other-python-spm test-dataset
test-dataset:
	pytest $(TESTS)/microsimulation/test_microsim.py --maxfail=0 $(if $(findstring --junitxml,$(PYTEST_ADDOPTS)),--junitxml=simulation-dataset.xml)
MICROSIMULATION_GROUPS := base social-security-current-law
test-microsimulation-compatibility:
	@failed=""; for group in $(MICROSIMULATION_GROUPS); do \
		$(MAKE) --no-print-directory test-microsimulation-$$group || failed="$$failed $$group"; \
	done; \
	if [ -n "$$failed" ]; then echo "Failed microsimulation groups:$$failed"; exit 1; fi
test-microsimulation-base:
	# Compatibility checks copy policy for differential/branch isolation. Keep
	# their heaps separate on this existing runner (local differential peak 7 GB).
	pytest $(TESTS)/microsimulation --maxfail=0 --ignore=$(TESTS)/microsimulation/test_social_security_current_law.py --ignore=$(TESTS)/microsimulation/test_microsim.py
test-microsimulation-social-security-current-law:
	# Only the two probes need a country system. Avoid importing another through
	# the empty parent conftest in the pytest process that compares their JSON.
	pytest $(TESTS)/microsimulation/test_social_security_current_law.py --confcutdir=$(TESTS)/microsimulation --maxfail=0 $(if $(findstring --junitxml,$(PYTEST_ADDOPTS)),--junitxml=simulation-social-security-current-law.xml)
# Local convenience: run both halves back to back.
test-other: test-other-python test-microsimulation
test-policy-contrib-python:
	pytest $$(find $(TESTS)/policy/contrib -name 'test*.py' -print) --maxfail=0
coverage:
	coverage combine
	coverage xml -i
documentation:
	jb clean docs
	jb build docs
	python policyengine_us/tools/add_plotly_to_book.py docs/_build
build:
	rm policyengine_us/data/storage/*.h5 | true
	python -m build
changelog:
	python .github/bump_version.py
	towncrier build --yes --version $$(python -c "import re; print(re.search(r'version = \"(.+?)\"', open('pyproject.toml').read()).group(1))")
dashboard:
	python policyengine_us/data/datasets/cps/enhanced_cps/update_dashboard.py
calibration:
	python policyengine_us/data/datasets/cps/enhanced_cps/run_calibration.py
clear-storage:
	rm -f policyengine_us/data/storage/*.h5
	rm -f policyengine_us/data/storage/*.csv.gz
	rm -rf policyengine_us/data/storage/*cache

# Run tests only for changed files
test-changed:
	@echo "Running tests for changed files..."
	@python policyengine_us/tests/run_selective_tests.py --verbose --debug
