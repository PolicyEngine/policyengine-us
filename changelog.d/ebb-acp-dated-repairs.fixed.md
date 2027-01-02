EBB and ACP use each home's own broadband bill and qualifying month when another home reports a net bill or meal approval. When a family reports January TANF status and at least one month of receipt, its first SNAP or TANF month sets the school meal start unless another qualification or an explicit meal entry applies. Without a January answer or any positive answer, annual TANF still counts from January.

In Florida in 2023, two families off Tribal lands with $1,560 annual bills and December SNAP each get $30 of ACP if one reports $180 of December-only TANF and the other reports no TANF or school attendance. If the first family's TANF starts in April, it gets $270 and the other still gets $30.

Enter `ebb_first_month` or `acp_first_month` for earlier enrollment or unreported approval, since December alone can pay $75 on Tribal lands or $50 elsewhere instead of $600 or $400 in 2021, and $75 or $30 instead of $900 or $360 in 2022–23.

In 2021, a blank SNAP amount beside a net bill and zero SNAP can still give December recipients $600 on Tribal lands or $400 elsewhere instead of $75 or $50.

Supply monthly gross bills in `fcc_monthly_broadband_cost` alongside `broadband_cost` when service or prices change.

Use `is_acp_eligible` for each home to exclude families that missed the February 7, 2024 enrollment cutoff. Enter `acp_may_2024_discount=0` if the provider passed through nothing, since a blank assumes the May ceiling.
