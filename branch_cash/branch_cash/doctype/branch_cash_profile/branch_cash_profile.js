// Copyright (c) 2026, Natnael Yonas and contributors
// For license information, please see license.txt

frappe.ui.form.on("Branch Cash Profile", {
	setup(frm) {
		frm.set_query("cash_account", () => ({
			filters: { company: frm.doc.company, account_type: "Cash", is_group: 0 },
		}));
		frm.set_query("cost_center", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
	},

	company(frm) {
		frm.set_value({ cash_account: null, cost_center: null });
	},
});
