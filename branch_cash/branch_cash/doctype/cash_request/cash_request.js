// Copyright (c) 2026, Natnael Yonas and contributors
// For license information, please see license.txt

frappe.ui.form.on("Cash Request", {
	setup(frm) {
		frm.set_query("branch", () => ({ query: "branch_cash.queries.branches" }));
		frm.set_query("expense_account", "items", () => ({
			query: "branch_cash.queries.expense_accounts",
			filters: { branch: frm.doc.branch },
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.trigger("show_position");
		}
		if (!frm.is_new() && frm.doc.workflow_state !== "Draft") {
			// The server refuses these changes too (R4)
			frm.set_read_only();
		}
		if (frm.doc.journal_entry && frappe.model.can_read("Journal Entry")) {
			frm.add_custom_button(__("Journal Entry"), () =>
				frappe.set_route("Form", "Journal Entry", frm.doc.journal_entry)
			);
		}
	},

	async branch(frm) {
		// Accounts belong to a company, so they may not fit the new branch
		frm.doc.items.forEach((row) => (row.expense_account = null));
		frm.refresh_field("items");
		await frm.events.show_position(frm);
	},

	async show_position(frm) {
		const branch = frm.doc.branch;
		if (!branch) return;

		const { message: position } = await frappe.call({
			method: "branch_cash.api.get_branch_position",
			type: "GET",
			args: { branch },
		});
		// The user may have picked another branch while this was loading
		if (!position || branch !== frm.doc.branch) return;

		frm.branch_position = position;
		if (frm.is_new()) {
			// The company decides the currency shown. The server fills in the cost
			// center, which branch staff have no permission to look up.
			frm.set_value({
				company: position.company,
				approval_limit: position.approval_limit,
			});
		}
		frm.events.show_headline(frm);
	},

	show_headline(frm) {
		const position = frm.branch_position;
		if (!position || position.branch !== frm.doc.branch) return;

		const money = (amount) => format_currency(amount, position.currency);
		const lines = [
			__("Cash in {0}: {1}. Waiting for approval: {2}.", [
				frappe.utils.escape_html(position.branch),
				money(position.balance),
				money(position.pending),
			]),
		];
		if (frm.doc.total_amount > position.balance) {
			lines.push(__("This request is more than the branch holds."));
		}
		if (frm.doc.total_amount > position.approval_limit) {
			lines.push(__("This amount also needs finance approval."));
		}
		const colour = frm.doc.total_amount > position.balance ? "red" : "blue";
		frm.dashboard.clear_headline();
		frm.dashboard.set_headline(lines.join(" "), colour);
	},

	set_total(frm) {
		// Shown while typing. The server works it out again when saving.
		const total = frm.doc.items.reduce((sum, row) => sum + flt(row.amount), 0);
		frm.set_value("total_amount", total);
		frm.set_value("needs_finance_approval", total > flt(frm.doc.approval_limit) ? 1 : 0);
		frm.events.show_headline(frm);
	},
});

frappe.ui.form.on("Cash Request Item", {
	amount: (frm) => frm.events.set_total(frm),
	items_remove: (frm) => frm.events.set_total(frm),
});
