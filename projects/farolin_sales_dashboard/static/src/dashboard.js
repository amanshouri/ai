/** @odoo-module **/
import { Component, onWillStart, onWillUnmount, useState } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';

export class FarolinSalesDashboard extends Component {
    static template = 'farolin_sales_dashboard.Dashboard';
    static props = ['*'];
    setup() {
        this.orm = useService('orm');
        this.notification = useService('notification');
        this.action = useService('action');
        this.state = useState({data: null, loading: true, error: '', from: '', to: '', selected: {}, metric: 'net', ai: {busy: false, text: '', error: ''}});
        this.chat = useState({scope: null, messages: [], question: '', busy: false, error: ''});
        this.request = 0;
        this.aiVersion = 0;
        this.destroyed = false;
        onWillUnmount(() => { this.destroyed = true; this.aiVersion++; });
        this.filters = [
            ['team', 'Sales team'], ['salesperson', 'Salesperson'], ['country', 'Country'],
            ['city', 'City'], ['order', 'Sales order'], ['payment', 'Payment status'],
            ['category', 'Product category'], ['customer', 'Customer'], ['product', 'Product'],
        ];
        this.cards = [
            ['gross', 'Gross price', 'AED'], ['discount', 'Discount', 'AED'],
            ['discount_pct', 'Weighted discount', '%'], ['net', 'Net price', 'AED'],
            ['taxed', 'Taxed price', 'AED'], ['qty', 'Total quantity', ''],
            ['customers', 'Customers', ''], ['cities', 'Cities', ''], ['invoices', 'Invoices & credits', ''],
            ['skus', 'SKUs', ''], ['salespeople', 'Salespeople', ''], ['teams', 'Sales teams', ''],
        ];
        this.panels = [
            ['salesperson', 'Salesperson'], ['city', 'City'], ['customer', 'Customer'],
            ['category', 'Product category'], ['team', 'Sales team'],
            ['segment', 'Customer tags · non-additive'], ['country', 'Country'], ['product', 'Product'],
        ];
        this.trends = [['net', 'Net sales · AED'], ['invoices', 'Invoices & credit notes'],
            ['customers', 'Unique customers'], ['discount_pct', 'Weighted discount · %'], ['skus', 'Unique SKUs']];
        onWillStart(() => this.load());
    }
    async load() {
        this.invalidateAI();
        this.closeManagementChat();
        const request = ++this.request;
        this.state.loading = true;
        this.state.error = '';
        try {
            const data = await this.orm.call('farolin.sales.dashboard', 'get_dashboard', [{
                date_from: this.state.from, date_to: this.state.to, selected: this.state.selected,
            }]);
            if (request !== this.request) return;
            this.state.data = data;
            this.state.from = data.date_from;
            this.state.to = data.date_to;
        } catch (error) {
            if (request !== this.request) return;
            this.state.error = error.data?.message || error.message || 'Unable to load report.';
        } finally {
            if (request === this.request) this.state.loading = false;
        }
    }
    invalidateAI() {
        this.aiVersion++;
        this.state.ai.text = '';
        this.state.ai.error = '';
    }
    switchMetric() {
        this.state.metric = this.state.metric === 'net' ? 'qty' : 'net';
        this.invalidateAI();
    }
    async analyze() {
        return this.runAnalysis('get_ai_analysis');
    }
    async analyzeWithManagementAgent() {
        return this.runAnalysis('get_management_agent_analysis');
    }
    openManagementAgent() {
        if (this.state.loading || this.state.error) return;
        this.chat.scope = {
            filters: this.currentFilters(),
            labels: this.chips.map(chip => chip.dimension + ': ' + chip.label),
        };
    }
    closeManagementChat() {
        Object.assign(this.chat, {scope: null, messages: [], question: '', busy: false, error: ''});
    }
    currentFilters() {
        return {date_from: this.state.from, date_to: this.state.to,
            selected: JSON.parse(JSON.stringify(this.state.selected))};
    }
    async askManagementAgent() {
        const scope = this.chat.scope;
        const question = this.chat.question.trim();
        if (!scope || this.chat.busy || !question) return;
        this.chat.busy = true;
        this.chat.error = '';
        try {
            const result = await this.orm.call('farolin.sales.dashboard', 'ask_management_agent', [
                scope.filters, [...this.chat.messages.slice(-10), question],
            ]);
            if (!this.destroyed && this.chat.scope === scope) {
                this.chat.messages.push(question, result.text);
                this.chat.question = '';
            }
        } catch (error) {
            if (!this.destroyed && this.chat.scope === scope) {
                this.chat.error = error.data?.message || 'The agent could not answer. Try again.';
            }
        } finally {
            if (!this.destroyed && this.chat.scope === scope) this.chat.busy = false;
        }
    }
    async runAnalysis(method) {
        if (this.state.ai.busy || this.state.loading || this.state.error || !this.state.data?.line_count) return;
        const version = this.aiVersion;
        const filters = this.currentFilters();
        this.state.ai.busy = true;
        this.state.ai.text = '';
        this.state.ai.error = '';
        try {
            const result = await this.orm.call('farolin.sales.dashboard', method, [filters]);
            if (!this.destroyed && version === this.aiVersion && !this.state.loading) this.state.ai.text = result.text;
        } catch (error) {
            if (!this.destroyed && version === this.aiVersion) this.state.ai.error = error.data?.message || 'Analysis could not be received. The report remains available.';
        } finally {
            if (!this.destroyed) this.state.ai.busy = false;
        }
    }
    number(value, decimals = 0) {
        return new Intl.NumberFormat('en-US', {maximumFractionDigits: decimals}).format(value || 0);
    }
    select(key, id) {
        const current = this.state.selected[key] || [];
        this.state.selected[key] = current.includes(id) ? current.filter(value => value !== id) : [...current, id];
        return this.load();
    }
    filterChange(key, event) {
        if (event.target.value !== '') this.select(key, event.target.value);
        event.target.value = '';
    }
    clear() { this.state.selected = {}; return this.load(); }
    get chips() {
        const options = this.state.data?.options || {};
        return Object.entries(this.state.selected).flatMap(([key, values]) => values.map(id => ({
            key, id, label: (options[key] || []).find(item => item.id === id)?.label || id,
            dimension: [...this.filters, ...this.panels, ['month', 'Month']].find(item => item[0] === key)?.[1] || key,
        })));
    }
    rows(key) { return this.state.data?.charts[key] || []; }
    active(key, id) { return (this.state.selected[key] || []).includes(id); }
    barStyle(key, row, metric = this.state.metric) {
        const max = Math.max(...this.rows(key).map(item => Math.abs(item[metric])), 1);
        return `width:${Math.max(0.5, Math.abs(row[metric]) / max * 100)}%;background:${row[metric] < 0 ? '#b95555' : '#713348'}`;
    }
    async openInvoices() {
        // Open only invoices visible in the same date/company scope. Selection remains on dashboard.
        return this.action.doAction({
            type: 'ir.actions.act_window', name: 'Posted customer invoices and credit notes',
            res_model: 'account.move', views: [[false, 'list'], [false, 'form']],
            domain: [['state', '=', 'posted'], ['move_type', 'in', ['out_invoice', 'out_refund']],
                ['invoice_date', '>=', this.state.from], ['invoice_date', '<=', this.state.to]],
            context: {create: false},
        });
    }
}
registry.category('actions').add('farolin_sales_dashboard', FarolinSalesDashboard);
