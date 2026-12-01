/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { rpc } from "@web/core/network/rpc";
import { browser } from "@web/core/browser/browser";
import { cookie } from "@web/core/browser/cookie";

export class SaigonTradeLanguageSwitcher extends Component {
    static template = "sgt_theme_saigontrade.LanguageSwitcher";
    static components = { Dropdown, DropdownItem };
    static props = {};

    setup() {
        const initialLang = user.context?.lang || "vi_VN";
        this.state = useState({
            currentLang: initialLang,
            languages: [
                { code: "vi_VN", name: "Tiếng Việt", flag: "🇻🇳" },
                { code: "en_US", name: "English (US)", flag: "🇬🇧" },
            ],
            loading: false,
        });

        onWillStart(async () => {
            try {
                const res = await rpc("/saigontrade/get_active_langs", {});
                if (res && res.languages && res.languages.length > 0) {
                    this.state.languages = res.languages;
                    if (res.current_lang) {
                        this.state.currentLang = res.current_lang;
                    }
                }
            } catch (err) {
                // Keep default list on fallback
            }
        });
    }

    get currentLangCode() {
        return this.state.currentLang;
    }

    get currentLangFlag() {
        const found = this.state.languages.find((l) => l.code === this.state.currentLang);
        return found ? found.flag : "🌐";
    }

    get currentLangName() {
        const found = this.state.languages.find((l) => l.code === this.state.currentLang);
        return found ? found.name : (this.state.currentLang === "vi_VN" ? "Tiếng Việt" : "English");
    }

    get availableLanguages() {
        return this.state.languages;
    }

    async switchLanguage(langCode) {
        if (langCode === this.state.currentLang || this.state.loading) {
            return;
        }
        this.state.loading = true;
        try {
            // Set cookie for frontend
            cookie.set("frontend_lang", langCode, 365 * 24 * 3600);

            // Call server route to update user's language
            await rpc("/saigontrade/set_lang", { lang: langCode });
        } catch (e) {
            console.error("Failed to switch language:", e);
        } finally {
            // Reload page to reflect language across all views, menus, and models
            browser.location.reload();
        }
    }
}

export const systrayLanguageSwitcher = {
    Component: SaigonTradeLanguageSwitcher,
};

// Add to systray: sequence 10 places it nicely in the navbar
registry.category("systray").add("sgt_language_switcher", systrayLanguageSwitcher, { sequence: 10 });

// Also add a quick toggle item to user avatar menu
function languageUserMenuItem(env) {
    const isVi = (user.context?.lang || "vi_VN") === "vi_VN";
    const targetLang = isVi ? "en_US" : "vi_VN";
    const label = isVi ? "🇬🇧 Switch to English" : "🇻🇳 Chuyển sang Tiếng Việt";
    return {
        type: "item",
        id: "sgt_switch_language_item",
        description: label,
        callback: async () => {
            cookie.set("frontend_lang", targetLang, 365 * 24 * 3600);
            try {
                await rpc("/saigontrade/set_lang", { lang: targetLang });
            } catch (err) {
                console.error("Failed to switch language:", err);
            }
            browser.location.reload();
        },
        sequence: 45,
    };
}

registry.category("user_menuitems").add("sgt_switch_language_item", languageUserMenuItem);
