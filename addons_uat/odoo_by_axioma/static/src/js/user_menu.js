/** @odoo-module **/
import { registry } from "@web/core/registry";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";

function axiomaitRedirectItem(env) {
    // URL externa
    const url = 'https://axiomait.odoo.com/my';
    
    return {
        type: "item",
        id: "axiomait_my",
        description: _t("Portal Axioma"),
        href: url,
        callback: () => {
            browser.open(url, "_blank");
        },
        sequence: 50,
    };
}

// Registro el nuevo elemento en el menú de usuario
registry.category("user_menuitems").add("axiomait_my", axiomaitRedirectItem);
