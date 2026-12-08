/** @odoo-module **/
import { Component, onWillStart, onWillUnmount, useState } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';

export class FarolinExpiry extends Component {
    static template = 'farolin_sales_dashboard.Expiry';
    static props = ['*'];
    setup() {
        this.orm = useService('orm');
        this.state = useState({data: null, selected: {}, busy: false, error: '', aiBusy: false, aiText: '', aiError: '', offset: 0});
        this.version = 0;
        this.request = 0;
        this.destroyed = false;
        this.filters = [['code', 'Product Code'], ['product', 'Variant Name'], ['type', 'Product Type'],
            ['category', 'Products Category'], ['lot_category', 'Lot Number Category'], ['brand', 'Product Brand']];
        onWillUnmount(() => { this.destroyed = true; this.version++; this.request++; });
        onWillStart(() => this.load());
    }
    snapshot() { return {selected: JSON.parse(JSON.stringify(this.state.selected))}; }
    async load(offset = 0) {
        this.version++;
        this.state.aiText = ''; this.state.aiError = '';
        const request = ++this.request;
        this.state.busy = true; this.state.error = '';
        try {
            const data = await this.orm.call('farolin.expiry.dashboard', 'get_report', [this.snapshot(), offset]);
            if (this.destroyed || request !== this.request) return;
            this.state.data = data; this.state.offset = data.offset;
        } catch (error) {
            if (!this.destroyed && request === this.request) this.state.error = error.data?.message || 'Report unavailable. Try Refresh.';
        } finally { if (!this.destroyed && request === this.request) this.state.busy = false; }
    }
    active(key, id) { return (this.state.selected[key] || []).includes(id); }
    select(key, id) {
        const values = this.state.selected[key] || [];
        this.state.selected[key] = values.includes(id) ? values.filter(v => v !== id) : [...values, id];
        return this.load();
    }
    choose(key, event) { const id = event.target.value; event.target.value = ''; if (id) return this.select(key, id); }
    clear() { this.state.selected = {}; return this.load(); }
    clearLocations() { this.state.selected.location = []; return this.load(); }
    get chips() {
        return Object.entries(this.state.selected).flatMap(([key, values]) => values.map(id => ({key, id,
            label: (this.state.data?.options[key] || []).find(v => v.id === id)?.label || id})));
    }
    number(value) { return new Intl.NumberFormat('en-US', {maximumFractionDigits: 2}).format(value); }
    async analyze() {
        if (this.state.aiBusy || this.state.busy || this.state.error || !this.state.data?.total) return;
        const version = this.version, filters = this.snapshot();
        this.state.aiBusy = true; this.state.aiText = ''; this.state.aiError = '';
        try {
            const result = await this.orm.call('farolin.expiry.dashboard', 'analyze', [filters]);
            if (!this.destroyed && version === this.version) this.state.aiText = result.text;
        } catch (error) {
            if (!this.destroyed && version === this.version) this.state.aiError = error.data?.message || 'Analysis unavailable; the report remains available.';
        } finally { if (!this.destroyed) this.state.aiBusy = false; }
    }
}
registry.category('actions').add('farolin_expiry_dashboard', FarolinExpiry);
