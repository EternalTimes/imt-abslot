// luci-app-abslot
function abslotExtend(spec) {
    const render = spec.render;
    spec.render = async function(...args) {
        const content = await render.apply(this, args);
        try {
            const helper = await L.require('abslotinfo');
            return await helper.decorate('AB_PAGE', content);
        } catch (e) {
            console.warn('abslot', e);
            return content;
        }
    };
    return view.extend(spec);
}
