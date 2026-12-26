// Copyright (c) 2026, Natnael Yonas and contributors
// For license information, please see license.txt

frappe.query_reports["Branch Cash Position"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		const text = default_formatter(value, row, column, data);
		// More has been asked for than the branch holds
		if (column.fieldname === "pending" && data && data.pending > data.closing) {
			return `<span class="text-danger">${text}</span>`;
		}
		return text;
	},
};
