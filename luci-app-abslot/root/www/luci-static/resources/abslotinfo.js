'use strict';
'require baseclass';
'require rpc';
'require ui';

const status = rpc.declare({ object:'abslot', method:'status', reject:true });
const mounts = rpc.declare({ object:'luci', method:'getMountPoints', expect:{ result:[] } });
function destination(tab) { return L.url('admin','system','abslot') + '#' + tab; }

function protectPackages(root, apps) {
    const shared = new Set(apps.map(a => a.name));
    if (shared.has('mihomo')) shared.add('mihomo-alpha');
    const mark = el => {
        if (!shared.has(el.dataset.package)) return;
        el.textContent = '管理共享应用';
        el.title = '在共享分区管理程序版本，APK 记录仅代表系统集成包。';
        el.className = 'btn cbi-button cbi-button-neutral';
    };
    const scan = el => {
        if (el.nodeType !== 1) return;
        if (el.matches('[data-package]')) mark(el);
        el.querySelectorAll('[data-package]').forEach(mark);
    };
    scan(root);
    new MutationObserver(changes => {
        for (const c of changes) c.addedNodes.forEach(scan);
    }).observe(root,{childList:true,subtree:true});
    root.addEventListener('click', ev => {
        const trigger = ev.target.closest('[data-package]');
        if (!trigger || !shared.has(trigger.dataset.package)) return;
        ev.preventDefault();
        ev.stopImmediatePropagation();
        window.location.assign(destination('apps'));
    }, true);
}

return baseclass.extend({
    async decorate(page, content) {
        const box = E('div', {}, content);
        const [s, list] = await Promise.all([status(),mounts()]);
        const free = path => {
            const m = list.find(item => item.mount === path);
            return m ? (m.avail / 1073741824).toFixed(2) + ' GiB 可用' : '未挂载';
        };
        let tab = 'config', label = '查看配置保存位置';
        let text = 'Nikki 基本设置和混入文件保存在系统 ' + s.active +
            '。配置文件、订阅与运行缓存保存在 /data，切换系统后继续共用。';
        if (page.startsWith('nikki/') && !s.apps.some(a => a.name === 'mihomo')) return box;
        if (page === 'package-manager') {
            tab = 'apps';
            label = '管理共享应用';
            text = 'APK 安装到系统 ' + s.active + '（/，' + free('/') +
                '），手动安装的包仅在本槽生效。共享应用位于 /data（' + free('/data') +
                '）。本地上传的 APK 暂存在 /tmp。';
            const disk = box.querySelector('#disk-space-label');
            if (disk) disk.textContent = '系统 ' + s.active + ' 空间';
            protectPackages(box, s.apps);
        } else if (page === 'system/mounts') {
            tab = 'storage';
            label = '查看分区用途';
            text = (s.disk || 'mmcblk0') + ' 的第 1 分区用于引导，第 2 和第 3 分区分别是系统 A 和 B，第 4 分区挂载到 /data。修改共享挂载点会影响两个系统。';
        } else if (page === 'system/flash') {
            tab = 'upgrade';
            label = '升级与回滚';
            text = '此处生成系统配置备份。请另行备份 /data 下的应用和数据。系统更新使用签名的备用槽镜像。';
        }
        box.prepend(E('div', { class:'alert-message ' + (s.shared ? 'notice' : 'warning') }, [
            E('p', {}, document.createTextNode(text)),
            E('a', { href:destination(tab) }, label + ' →')
        ]));
        return box;
    }
});
