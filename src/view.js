'use strict';
'require view';
'require rpc';
'require ui';

const status = rpc.declare({ object: 'imt.ab', method: 'status' });
const rollback = rpc.declare({ object: 'imt.ab', method: 'rollback', reject: true });

return view.extend({
    load: function() { return status(); },
    render: function(s) {
        const mode = { normal: '正常', trial: '试运行', button: '按键恢复', fallback: '引导回退' };
        const button = E('button', {
            'class': 'btn cbi-button-negative',
            'click': function() {
                if (!window.confirm('切换到系统 ' + s.standby + ' 并立即重启？将使用该系统上次保存的配置。')) return;
                button.disabled = true;
                ui.showModal('正在切换系统', [E('p', { class: 'spinning' }, '正在等待路由器重新上线…')]);
                rollback().catch(function() {
                    ui.addNotification(null, E('p', {}, '连接已中断或切换失败，请在重连后核对当前系统。'));
                });
                window.setTimeout(function() { ui.awaitReconnect(window.location.host); }, 6000);
            }
        }, '回滚到系统 ' + s.standby);
        button.disabled = !s.ready || !L.hasViewPermission();
        return E('div', {}, [
            E('h2', {}, 'A/B 系统与回滚'),
            E('p', {}, '当前系统 ' + s.active + ' · ' + mode[s.mode] + ' · 已确认系统 ' + s.confirmed),
            E('p', {}, '备用系统 ' + s.standby + (s.ready ? ' 已就绪' : ' 尚未完成写入')),
            s.queued !== 'NONE' ? E('p', {}, '下次启动将试用系统 ' + s.queued.charAt(0)) : '',
            button
        ]);
    },
    handleSaveApply: null, handleSave: null, handleReset: null
});
