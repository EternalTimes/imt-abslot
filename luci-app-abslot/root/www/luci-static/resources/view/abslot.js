'use strict';
'require view';
'require rpc';
'require ui';

const status = rpc.declare({ object: 'abslot', method: 'status', reject: true });
const mounts = rpc.declare({ object: 'luci', method: 'getMountPoints', expect: { result: [] } });
const board = rpc.declare({ object: 'system', method: 'board' });
const switchOS = rpc.declare({ object: 'imt.ab', method: 'rollback', reject: true });
const methods = {};
for (const method of ['verify', 'update', 'rollback', 'disable'])
    methods[method] = rpc.declare({ object: 'abslot', method, params: ['name'], reject: true });

function size(n) {
    return n >= 1073741824 ? (n / 1073741824).toFixed(2) + ' GiB' : (n / 1048576).toFixed(1) + ' MiB';
}
function node(value) {
    return document.createTextNode(String(value));
}
function link(label, page) {
    return E('a', { class: 'btn cbi-button', href: L.url('admin', 'system', page) }, label);
}
function table(head, rows) {
    return E('div', { style: 'overflow-x:auto' }, E('table', { class: 'table' }, [
        E('tr', { class: 'tr table-titles' }, head.map(h => E('th', { class: 'th left' }, h))),
        ...rows.map(row => E('tr', { class: 'tr' }, row.map(v =>
            E('td', { class: 'td left' }, typeof v === 'string' ? node(v) : v))))
    ]));
}
function button(label, fn, locked, danger) {
    const b = E('button', { type: 'button', class: 'btn cbi-button ' +
        (danger ? 'cbi-button-negative' : 'cbi-button-action') }, label);
    b.disabled = locked;
    b.onclick = async function() {
        b.disabled = true;
        try { await fn(); }
        catch (err) { ui.addNotification(null, E('p', {}, node(err.message || '操作失败，请刷新状态。')), 'error'); }
        finally { b.disabled = locked; }
    };
    return b;
}
function storage(s, list) {
    const roles = ['引导', '系统 A', '系统 B', '共享应用与数据'];
    const rows = roles.map((role, i) => {
        const slot = i === 1 ? 'A' : i === 2 ? 'B' : '';
        const path = slot === s.active ? '/' : i === 3 ? '/data' : '';
        const m = list.find(item => item.mount === path);
        let note = '引导脚本';
        if (slot) note = slot === s.active ? '运行中' : s.ready ? '备用槽就绪' : '写入未完成';
        if (i === 3) note = s.shared ? '跨槽共享' : '挂载或布局异常';
        return [role, (s.disk || 'mmcblk0') + (/[0-9]$/.test(s.disk || 'mmcblk0') ? 'p' : '') + (i + 1), size(s.partitions[i] * 512), path || '—',
            m ? size(m.avail) : '—', note];
    });
    const tmp = list.find(m => m.mount === '/tmp');
    if (tmp) rows.push(['临时文件', 'tmpfs', size(tmp.size), '/tmp', size(tmp.avail), '重启清空']);
    return table(['用途', '设备', '分区容量', '挂载点', '可用空间', '状态'], rows);
}
function policy(p) {
    if (p.target.startsWith('/data/')) return '跨槽共享，系统回滚时保留';
    if (p.target.startsWith('/tmp/')) return '临时文件';
    if (p.path.startsWith('/etc/config/') || p.path === '/etc/dropbear') return '升级时复制，回滚时恢复旧槽配置';
    return '当前系统槽';
}
function appTable(s, canChange) {
    const rows = s.apps.map(a => {
        const tools = E('div', { style: 'display:flex;flex-wrap:wrap;gap:.4em' });
        const message = E('small', { role: 'status' });
        const add = (label, method, hint) => {
            tools.appendChild(button(label, async () => {
                if (hint && !window.confirm(a.name + ' · ' + hint)) return;
                const result = await methods[method](a.name);
                if (!result.ok) throw new Error(a.name + ' 操作失败，请检查签名、共享分区和更新锁。');
                if (method === 'verify') message.textContent = '校验通过';
                else {
                    window.alert('版本已切换。常驻程序需重启对应服务后生效。');
                    window.location.reload();
                }
            }, !s.shared || (method !== 'verify' && !canChange), method === 'disable'));
        };
        if (a.current) add('校验', 'verify');
        if (a.staged) add('安装已暂存包', 'update', '校验签名并切换到暂存版本？');
        if (a.previous) add(a.current ? '回滚' : '恢复', 'rollback', '切换到上一版本？共享数据会保留。');
        if (a.current && ['7z','htop','btop'].includes(a.name)) add('停用', 'disable', '停用并保留现有文件？');
        tools.appendChild(message);
        return [a.name, (a.current || (s.shared ? '已停用或缺失' : '不可用')).replace(/^versions\//, ''),
            (a.previous || '—').replace(/^versions\//, ''), a.kib ? size(a.kib * 1024) : '—', tools];
    });
    return table(['应用', '当前构建', '上一构建', '总占用', '操作'], rows);
}
return view.extend({
    load() { return Promise.all([status(), mounts(), board()]); },
    render([s, list, info]) {
        const canChange = L.hasViewPermission() && s.active === s.confirmed && s.queued === 'NONE';
        const mode = { normal: '正常', trial: '试运行', fallback: '引导回退', button: '按键恢复' };
        const action = button('切换到 ' + s.standby + ' 并重启', async () => {
            if (!window.confirm('立即重启进入 ' + s.standby + ' 槽？网络会中断，系统配置随槽位切换，共享数据保留。')) return;
            ui.showModal('正在切换系统', [E('p', { class: 'spinning' }, '重启后尝试重新连接…')]);
            window.setTimeout(() => ui.awaitReconnect(window.location.host), 6000);
            await switchOS();
        }, !L.hasViewPermission() || !s.ready || !s.shared, true);
        const tabs = {
            storage: ['分区', () => [storage(s, list), E('p', {}, '备用槽未挂载，无法读取其可用空间。'), link('挂载点', 'mounts')]],
            apps: ['共享应用', () => [
                E('p', {}, '程序存放在 /data/apps。将已签名的单个应用包放入 /data/update/apps/应用名 后刷新，即可单独安装。'),
                appTable(s, canChange), link('管理系统 APK', 'package-manager')]],
            config: ['配置保存位置', () => [
                table(['访问路径', '实际路径', '升级与回滚'], s.paths.map(p => [p.path, p.target, policy(p)]))]],
            upgrade: ['升级与回滚', () => [
                E('p', {}, '在构建机的 AB-Shared 目录执行以下命令，将签名系统包写入备用槽。'),
                E('pre', {}, '.\\stage.ps1 -Bundle .\\next'),
                E('p', {}, '写入完成后刷新此页，核对待试用槽再重启。连续三次试启动未确认后，下次启动回到原槽。'),
                E('p', {}, '手动切换直接确认目标槽并重启。两个槽共用 /data，应用版本和数据需单独恢复。'),
                action, ' ', link('配置备份', 'flash'), ' ', link('重启', 'reboot')]]
        };
        const body = E('div', { class: 'cbi-section' });
        const nav = E('div', { style: 'display:flex;flex-wrap:wrap;gap:.5em;margin:1em 0' });
        const select = key => {
            if (!Object.prototype.hasOwnProperty.call(tabs,key)) key='storage';
            for (const b of nav.children) {
                b.className = 'btn cbi-button' + (b.dataset.tab === key ? ' cbi-button-positive' : '');
                b.setAttribute('aria-pressed', b.dataset.tab === key ? 'true' : 'false');
            }
            body.replaceChildren(...tabs[key][1]());
        };
        for (const key of Object.keys(tabs)) {
            nav.appendChild(E('button', { type:'button', 'data-tab':key, click:() => {
                history.replaceState(null, '', '#'+key); select(key);
            } }, tabs[key][0]));
        }
        select(location.hash.slice(1));
        return E('div', {}, [
            E('h2', {}, 'A/B 分区与应用'),
            E('p', {}, node((s.profile || 'imt-r2s-shared-v2') + ' · 当前系统 ' + s.active + ' · ' + (mode[s.mode] || s.mode) +
                ' · 已确认 ' + s.confirmed + ' · ' + info.release.revision + ' · Linux ' + info.kernel)),
            !s.shared ? E('div', { class:'alert-message warning' }, '共享区不可用，请检查 /data。') : '',
            s.queued !== 'NONE' ? E('p', {}, node('下次试启动 ' + s.queued.charAt(0) + ' 槽')) : '',
            s.issues && s.issues.length ? E('div', { class:'alert-message warning' },
                node('共享链接或协调入口异常，请检查 ' + s.issues.join('、'))) : '',
            nav, body
        ]);
    },
    handleSave:null, handleSaveApply:null, handleReset:null
});
