"""Browser regression for the order battery widget, with synthetic assessments."""
from pathlib import Path
import os
import unittest

from test_public_identity_visual import contrast, sync_playwright

STATIC = Path(__file__).resolve().parents[1] / 'static'
VALUES = (0, 0.1, 15, 20, 36, 39.9, 40, 45, 59.9, 60, 65, 79.9, 80, 85, 89.9, 90, 99.9, 100)
TONES = ('rojo',)*6 + ('naranja',)*3 + ('amarillo',)*3 + ('verde',)*3 + ('esmeralda',)*3
COLORS = {
    'dark': ('rgb(255, 129, 144)', 'rgb(255, 163, 103)', 'rgb(255, 215, 102)',
             'rgb(18, 235, 186)', 'rgb(81, 232, 173)'),
    'light': ('rgb(179, 38, 64)', 'rgb(163, 65, 11)', 'rgb(121, 86, 0)',
              'rgb(7, 109, 86)', 'rgb(8, 117, 81)'),
}

SHELL_7 = [(0, 0, 72, 36), (4, 4, 64, 28), (73, 9, 9, 18)]
SLOTS_7 = [(8 + 11.8 * i, 8, 8.8, 20) for i in range(5)]


@unittest.skipUnless(sync_playwright, 'La regresión requiere Python Playwright.')
class OrderBatteryVisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        selected = os.getenv('BATTERY_BROWSER', 'chromium')
        executable = os.getenv('BATTERY_BROWSER_EXECUTABLE')
        if selected == 'edge':
            cls.browser = pw.chromium.launch(channel='msedge')
        else:
            engine = pw.firefox if selected == 'firefox' else pw.chromium
            if not Path(executable or engine.executable_path).is_file():
                raise unittest.SkipTest(f'Falta el navegador para la regresión: {selected}.')
            cls.browser = engine.launch(executable_path=executable)
        cls.addClassCleanup(cls.browser.close)
        app = (STATIC / 'app.js').read_text()
        helpers = '\n'.join(line for line in app.splitlines() if line.startswith(
            ('function el(', 'function button(', 'function field(', 'function smallDialog(', 'function closeIcon(', 'function formatOrderDate(')))
        icons = app[app.index('const PA_ICONS='):app.index('const systemIcons=')]
        cls.component = helpers + '\n' + icons + '\n' + app[app.index('const {states:BATTERY_STATES'):app.index('function equipmentGroupSection(')]

    def page(self, width, theme, motion='no-preference'):
        page = self.browser.new_page(viewport={'width': width, 'height': 720}, reduced_motion=motion)
        self.addCleanup(page.close)
        page.route('**/*', lambda route: route.fulfill(
            content_type='text/html',
            body='<main id="module-content"><div class="equip-cards equip-picker"></div></main>'))
        page.goto('http://battery.test')
        page.evaluate('(theme)=>{if(theme==="light")document.documentElement.dataset.theme=theme}', theme)
        for file in ('design-tokens.css', 'battery-widget.css', 'app.css'):
            page.add_style_tag(path=STATIC / file)
        page.add_script_tag(path=STATIC / 'battery-widget.js')
        page.add_script_tag(content=self.component + """
            const admin=()=>true;
            const requestModalClose=dialog=>dialog.close();
            let fixtureResponse={available:true,battery:{id:0,status:'evaluada',percent:85},history:[]};
            const api=async()=>fixtureResponse;
            const record=percent=>({status:percent===null?'pendiente':'evaluada',percent});
            const addBattery=(percent,id)=> {
                const card=el('div',undefined,'equip-card equip-tab equip-battery-card');
                card.append(batteryIndicator({id,battery:record(percent)}));
                document.querySelector('.equip-picker').append(card);
            };
        """)
        return page

    def test_advanced_dialog_tabs_selects_and_alert_at_responsive_sizes(self):
        for width, theme in ((320, 'dark'), (390, 'light'), (768, 'dark'), (1280, 'dark')):
            with self.subTest(width=width, theme=theme):
                page = self.page(width, theme, 'reduce')
                page.add_script_tag(path=STATIC / 'ui-select.js')
                page.add_script_tag(content="""
                    const fixture={
                        available:true,advanced_available:true,
                        battery:{id:82,status:'evaluada',percent:85,
                            advanced:{battery_key:'pack-1',hazards:['inflamacion']}},
                        history:[{id:82,status:'evaluada',percent:85,created_at:'2026-11-27T09:15',
                            actor:'Personal ficticio',advanced:{battery_key:'pack-1'},
                            previous:{status:'pendiente',percent:null}}],
                    };
                """)
                page.evaluate('()=>{fixtureResponse=fixture;return openBatteryDiagnosis(82)}')
                dialog = page.get_by_role('dialog')
                self.assertEqual(dialog.get_by_role('tab').count(), 3)
                self.assertTrue(dialog.get_by_role('alert').is_visible())
                self.assertEqual(dialog.locator('.battery-advanced-panel[open]').count(), 0)
                control = dialog.locator('[name=status]')
                control.focus()
                control.press('ArrowDown')
                menu = dialog.get_by_role('listbox')
                self.assertTrue(menu.is_visible())
                self.assertTrue(menu.locator('[aria-selected=true] .ui-select-check').is_visible())
                self.assertEqual(menu.evaluate('node=>getComputedStyle(node).animationName'), 'none')
                fg, bg = menu.evaluate('node=>[getComputedStyle(node).color,getComputedStyle(node).backgroundColor]')
                self.assertGreater(contrast(fg, bg), 4.5)
                control.press('Escape')
                self.assertFalse(menu.is_visible())
                self.assertTrue(dialog.is_visible())
                self.assertTrue(control.evaluate('node=>node===document.activeElement'))
                dialog.get_by_text('Mediciones eléctricas avanzadas', exact=True).click()
                self.assertTrue(dialog.locator('[name=battery_nominal]').is_visible())
                self.assertTrue(dialog.locator('[name=battery_measured]').is_disabled())
                dialog.get_by_text('Condición física y eléctrica', exact=True).click()
                self.assertEqual(dialog.locator('.battery-tool-card[open]').count(), 1)
                self.assertFalse(dialog.locator('[name=battery_nominal]').is_visible())
                self.assertTrue(dialog.evaluate('node=>node.scrollWidth<=node.clientWidth+1'))
                tab = dialog.get_by_role('tab', name='Diagnóstico')
                tab.focus()
                tab.press('ArrowRight')
                self.assertEqual(dialog.get_by_role('tab', name='Reemplazo').get_attribute('aria-selected'), 'true')
                self.assertTrue(dialog.get_by_role('alert').is_visible())
                dialog.get_by_role('tab', name='Historial').click()
                self.assertEqual(dialog.locator('.battery-evolution-plot circle').count(), 2)

    def test_enterprise_dialog_has_one_scroll_region_and_fixed_actions(self):
        captures = os.getenv('BATTERY_CAPTURE_DIR')
        for width, height in ((1920, 1080), (1366, 768), (1280, 720), (768, 1024), (390, 844)):
            with self.subTest(width=width, height=height):
                page = self.page(width, 'dark', 'reduce')
                page.set_viewport_size({'width': width, 'height': height})
                page.add_script_tag(path=STATIC / 'ui-select.js')
                page.evaluate("""()=>{
                    document.body.dataset.page='dashboard';
                    fixtureResponse={available:true,advanced_available:true,
                        battery:{id:82,status:'evaluada',percent:85,created_at:'2026-11-28T09:30:00-05:00',
                            advanced:{battery_key:'fixture',hazards:['inflamacion']}},
                        history:[]};
                    return openBatteryDiagnosis(82);
                }""")
                dialog = page.get_by_role('dialog', name='Gestión de batería')
                self.assertTrue(dialog.get_by_role('heading', name='Gestión de batería').is_visible())
                self.assertEqual(dialog.get_by_role('tab').locator('svg').count(), 3)
                self.assertEqual(dialog.locator('.battery-tool-card').count(), 4)
                self.assertTrue(dialog.get_by_text('Battery Health Premium 7.1',exact=True).is_visible())
                self.assertEqual(dialog.locator('.equip-battery-widget').first.get_attribute('data-battery-engine'), '7.1')
                self.assertEqual(dialog.locator('.battery-advanced-panel[open]').count(), 0)
                self.assertTrue(dialog.get_by_role('alert').is_visible())
                if width >= 768:
                    self.assertTrue(dialog.locator('.battery-tool-grid').evaluate('node=>node.getBoundingClientRect().bottom <= node.closest(".battery-dialog-body").getBoundingClientRect().bottom'))
                self.assertEqual(dialog.evaluate('node=>getComputedStyle(node).overflowY'), 'hidden')
                self.assertEqual(dialog.locator('.battery-dialog-body').evaluate('node=>getComputedStyle(node).overflowY'), 'auto')
                self.assertTrue(dialog.evaluate('node=>node.scrollWidth<=node.clientWidth+1 && node.clientHeight<=innerHeight*.9'))
                footer = dialog.locator('.battery-footer')
                initial = footer.bounding_box()
                if captures:
                    path = Path(captures)
                    path.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=path / f'bateria-{width}x{height}.png')
                dialog.get_by_text('Mediciones eléctricas avanzadas', exact=True).click()
                dialog.locator('.battery-dialog-body').evaluate('node=>node.scrollTop=node.scrollHeight')
                self.assertEqual(initial['y'], footer.bounding_box()['y'])
                self.assertTrue(dialog.get_by_role('button', name='Guardar').is_visible())
                self.assertTrue(dialog.get_by_role('alert').is_visible())

    def test_pending_overview_uses_one_visible_label_and_no_percent(self):
        page = self.page(768, 'dark', 'reduce')
        page.evaluate("""()=>{
            fixtureResponse={available:true,advanced_available:true,
             battery:{id:0,status:'pendiente',percent:null},history:[]};
            return openBatteryDiagnosis(82);
        }""")
        summary = page.locator('.battery-overview')
        self.assertEqual(summary.inner_text().count('Pendiente de diagnóstico'), 1)
        self.assertIn('Salud — · Desgaste —', summary.inner_text())
        self.assertNotIn('%', summary.inner_text())
        self.assertEqual(summary.locator('.battery-overview-state').get_attribute('data-state'), 'pendiente')
        self.assertFalse(summary.locator('.equip-battery-percent').is_visible())

    def test_geometry_colors_and_proportions_across_viewports(self):
        for width, theme in ((320, 'light'), (390, 'dark'), (768, 'light'), (1280, 'dark')):
            with self.subTest(width=width, theme=theme):
                page = self.page(width, theme, 'reduce')
                page.evaluate('(values)=>values.forEach(addBattery)', [*VALUES, None])
                widgets = page.locator('.equip-battery-widget')
                observed = widgets.evaluate_all("""nodes=>nodes.map(n=>{
                    const icon=n.querySelector('.equip-battery-icon');
                    const caseNode=n.querySelector('.equip-battery-case');
                    const rim=n.querySelector('.equip-battery-rim');
                    const terminal=n.querySelector('.equip-battery-terminal');
                    const slots=[...n.querySelectorAll('.equip-battery-slot')];
                    const levels=[...n.querySelectorAll('.equip-battery-level')];
                    const origin=icon.getBoundingClientRect();
                    const box=el=>{const r=el.getBoundingClientRect();return [r.x-origin.x,r.y-origin.y,r.width,r.height];};
                    const text=document.createRange();text.selectNodeContents(n.querySelector('.equip-battery-title'));
                    const style=getComputedStyle(n);
                    const inner=n.getBoundingClientRect().right-parseFloat(style.borderRightWidth)-parseFloat(style.paddingRight);
                    return {tone:n.dataset.tone, color:getComputedStyle(icon).color,
                        condition:getComputedStyle(n.querySelector('.equip-battery-condition')).color,
                        engine:n.dataset.batteryEngine,
                        segments:slots.length,
                        shell:[box(caseNode),box(rim),box(terminal)],
                        slots:slots.map(box), titleRoom:inner-text.getBoundingClientRect().right,
                        fill:levels.map(r=>Number(r.style.getPropertyValue('--battery-fill'))),
                        size:[n.offsetWidth,n.offsetHeight,icon.getBoundingClientRect().width],
                        height:n.offsetHeight,
                        overflow:n.scrollWidth>n.clientWidth || n.scrollHeight>n.clientHeight};
                })""")
                for item, value, tone in zip(observed, VALUES, TONES):
                    self.assertEqual(item['tone'], tone)
                    self.assertEqual(item['engine'], '7.1')
                    self.assertEqual(item['segments'], 5)
                    self.assertEqual(item['color'], COLORS[theme][('rojo', 'naranja', 'amarillo', 'verde', 'esmeralda').index(tone)])
                    self.assertEqual(item['condition'], item['color'])
                    self.assertGreater(contrast(item['color'], 'rgb(255,255,255)' if theme == 'light'
                                                else 'rgb(21,40,61)'), 4.5)
                    self.assertEqual(item['height'], 84)
                    # Geometría 7.0 aprobada: carcasa, borde, terminal y cinco ranuras en píxeles.
                    for actual, expected in zip([*item['shell'], *item['slots']], SHELL_7 + SLOTS_7, strict=True):
                        for got, want in zip(actual, expected, strict=True):
                            self.assertAlmostEqual(got, want, delta=.05)
                    self.assertGreaterEqual(item['titleRoom'], 5)
                    for segment, actual in enumerate(item['fill']):
                        self.assertAlmostEqual(actual, min(1, max(0, value / 20 - segment)))
                    self.assertEqual(item['size'], observed[0]['size'])
                    self.assertFalse(item['overflow'])
                self.assertEqual(observed[-1]['tone'], 'pendiente')
                self.assertEqual(observed[-1]['size'], observed[0]['size'])
                self.assertEqual(observed[-1]['fill'], [0] * 5)
                self.assertIn('Pendiente de diagnóstico', widgets.last.inner_text())
                self.assertNotIn('%', widgets.last.inner_text())
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth'))

    def test_selected_card_keeps_border_without_halo_and_preserves_keyboard_focus(self):
        page = self.page(1280, 'dark', 'reduce')
        page.evaluate("""()=>{
            for(const [index,value] of [45,85].entries()){
                addBattery(value,index+1);
                const wrapper=document.querySelector('.equip-picker').lastElementChild;
                const tab=el('button','Equipo ficticio','equip-tab-select');
                tab.setAttribute('aria-selected',String(index===0));
                wrapper.prepend(tab);
            }
        }""")
        cards = page.locator('.equip-battery-card')
        widgets = page.locator('.equip-battery-widget')
        for index in range(2):
            card = cards.nth(index)
            tab = card.locator('.equip-tab-select')
            tab.evaluate("n=>n.setAttribute('aria-selected','true')")
            self.assertEqual(card.evaluate('n=>getComputedStyle(n).boxShadow'), 'none')
            self.assertEqual(card.evaluate('n=>getComputedStyle(n).borderTopWidth'), '1px')
            widget = widgets.nth(index)
            self.assertEqual(widget.evaluate('n=>getComputedStyle(n).animationName'), 'none')
            tab.evaluate("n=>n.setAttribute('aria-selected','false')")
        first = widgets.first
        self.assertIn('Desgaste elevado', first.inner_text())
        self.assertIn('Desgaste: 55 %', first.inner_text())
        self.assertEqual(first.locator('.equip-battery-level').evaluate_all(
            "nodes=>nodes.map(n=>Number(n.style.getPropertyValue('--battery-fill')))"), [1, 1, .25, 0, 0])
        page.keyboard.press('Tab')
        self.assertTrue(cards.first.locator('.equip-tab-select').evaluate(
            "n=>document.activeElement===n && getComputedStyle(n).outlineStyle==='solid'"))

    def test_dialog_keyboard_transition_and_motion_controls(self):
        page = self.page(390, 'dark')
        page.evaluate('addBattery(85,1)')
        trigger = page.locator('.equip-battery-trigger')
        page.keyboard.press('Tab')
        self.assertTrue(trigger.evaluate('n=>n.matches(":focus-visible") && getComputedStyle(n).outlineWidth==="2px"'))
        page.keyboard.press('Enter')
        dialog = page.get_by_role('dialog')
        self.assertTrue(dialog.is_visible())
        wear = dialog.locator('[name=wear]')
        preview = dialog.locator('.equip-battery-preview')
        level = preview.locator('.equip-battery-level').first
        dialog.evaluate('node=>Promise.all(node.getAnimations().map(animation=>animation.finished))')
        before = preview.bounding_box()
        wear.fill('99,9')
        self.assertEqual(dialog.locator('[name=percent]').input_value(), '0,1')
        self.assertEqual(preview.get_attribute('data-tone'), 'rojo')
        self.assertEqual(level.evaluate('n=>getComputedStyle(n).transitionDuration'), '0.6s')
        page.wait_for_function("""()=>Math.abs(new DOMMatrix(getComputedStyle(
            document.querySelector('.equip-battery-preview .equip-battery-level')).transform).a-.005)<.0001""")
        self.assertEqual(preview.bounding_box(), before)
        dialog.get_by_text('Configuración avanzada',exact=True).click()
        toggle = dialog.get_by_label('Desactivar animaciones de batería')
        toggle.focus()
        page.keyboard.press('Space')
        self.assertTrue(toggle.is_checked())
        terminal = preview.locator('.equip-battery-case')
        self.assertEqual(terminal.evaluate('n=>getComputedStyle(n).animationName'), 'none')
        self.assertEqual(page.evaluate('localStorage.getItem(batteryMotionKey)'), '1')
        page.keyboard.press('Space')
        page.emulate_media(reduced_motion='reduce')
        self.assertEqual(terminal.evaluate('n=>getComputedStyle(n).animationName'), 'none')
        page.keyboard.press('Escape')
        self.assertFalse(dialog.locator('.battery-preferences').evaluate('node=>node.open'))
        page.keyboard.press('Escape')
        dialog.wait_for(state='detached')
        self.assertTrue(trigger.evaluate('n=>document.activeElement===n'))

    def test_animation_profiles_and_exact_band_edges(self):
        page = self.page(390, 'dark')
        page.evaluate('(values)=>values.forEach(addBattery)', [39.99, 40, 59.99, 60, 79.99, 80, 89.99, 90, None])
        widgets = page.locator('.equip-battery-widget')
        self.assertEqual(widgets.evaluate_all('nodes=>nodes.map(n=>n.dataset.tone)'), [
            'rojo', 'naranja', 'naranja', 'amarillo', 'amarillo', 'verde', 'verde', 'esmeralda', 'pendiente',
        ])
        profiles = widgets.evaluate_all("""nodes=>nodes.map(n=>['.equip-battery-case','.equip-battery-terminal',
            '.equip-battery-glow'].map(s=>{const c=getComputedStyle(n.querySelector(s));
                return [c.animationName,c.animationDuration];}))""")
        # Salud crítica (rojo) anima solo el relleno interior; el contorno queda para riesgo físico.
        self.assertEqual(profiles[0], [
            ['none', '0s'], ['none', '0s'], ['equip-battery-inner-pulse', '3.6s'],
        ])
        self.assertEqual(profiles[1][2], ['equip-battery-wave', '3.6s'])
        self.assertEqual(profiles[3][2], ['equip-battery-wave', '3.6s'])
        self.assertEqual(profiles[5][2], ['equip-battery-wave', '3.6s'])
        self.assertEqual(profiles[7][2], ['equip-battery-wave', '3.6s'])
        self.assertEqual(profiles[8], [['none', '0s']] * 3)

    def test_mount_on_existing_portal_node_runs_without_changing_fill(self):
        page = self.page(390, 'dark')
        page.evaluate("""()=>{
            const node=document.createElement('div');
            document.querySelector('main').append(node);
            BatteryWidget.render(node,()=> '')({status:'evaluada',percent:85});
        }""")
        widget = page.locator('.equip-battery-widget')
        widget.scroll_into_view_if_needed()
        page.wait_for_function("""()=>{
            const glow=document.querySelector('.equip-battery-glow');
            return glow.getAnimations().some(a=>a.playState==='running'&&a.currentTime>0);
        }""", timeout=1500)
        self.assertEqual(widget.locator('.equip-battery-level').evaluate_all(
            "nodes=>nodes.map(n=>Number(n.style.getPropertyValue('--battery-fill')))"), [1, 1, 1, 1, .25])
        self.assertEqual(widget.locator('.equip-battery-percent').inner_text(), '85 %')

    def test_shared_animation_runs_in_diagnosis_replacement_and_history(self):
        page = self.page(1280, 'dark')
        page.evaluate("""()=>{
            addBattery(85,1);
            fixtureResponse={available:true,advanced_available:true,
                battery:{id:2,status:'evaluada',percent:85, advanced:{
                    installation:{date:'2026-11-28',before_bp:5000}}},
                history:[{id:1,status:'evaluada',percent:65,created_at:'2026-11-28T09:30:00-05:00',
                    actor:'Personal ficticio',previous:{status:'pendiente'},advanced:{}}]};
        }""")
        page.locator('.equip-battery-trigger').click()
        dialog = page.get_by_role('dialog')
        for tab, selector, expected in (
            ('Diagnóstico', '.battery-overview', ['equip-battery-wave']),
            ('Reemplazo', '#battery-panel-1', ['equip-battery-wave', 'equip-battery-wave']),
            ('Historial', '#battery-panel-2 .battery-history', ['equip-battery-wave']),
        ):
            dialog.get_by_role('tab', name=tab).click()
            widgets = dialog.locator(selector).locator('.equip-battery-widget')
            self.assertEqual(widgets.count(), len(expected))
            for widget, profile in zip(widgets.all(), expected):
                widget.scroll_into_view_if_needed()
                glow = widget.locator('.equip-battery-glow').first
                glow.evaluate("""n=>new Promise((resolve,reject)=>{
                    const deadline=performance.now()+2000;
                    function check(){
                        const a=n.getAnimations()[0];
                        if(a?.playState==='running'&&a.currentTime>0)resolve();
                        else if(performance.now()>deadline)reject(new Error('El indicador visible no se anima.'));
                        else requestAnimationFrame(check);
                    }
                    check();
                })""")
                self.assertEqual(glow.evaluate('n=>getComputedStyle(n).animationName'), profile)

    def test_partial_fill_stays_aligned_during_wave(self):
        for width in (320, 390, 768, 1280):
            with self.subTest(width=width):
                page = self.page(width, 'dark')
                page.evaluate('()=>{addBattery(50,1);addBattery(85,2);addBattery(95,3)}')
                offsets = page.evaluate("""()=>[...document.querySelectorAll('.equip-battery-icon')].map(svg=>{
                    const level=[...svg.querySelectorAll('.equip-battery-level[data-battery-filled]')].at(-1);
                    const index=[...svg.querySelectorAll('.equip-battery-level')].indexOf(level);
                    const slot=svg.querySelectorAll('.equip-battery-slot')[index];
                    const fill=level.querySelector('.equip-battery-fill');
                    const wave=svg.querySelectorAll('.equip-battery-light')[index]
                        .querySelector('.equip-battery-glow').getAnimations()[0];
                    const width=slot.getBoundingClientRect().width;
                    const left=slot.getBoundingClientRect().left;
                    return [0, 342, 684, 1080, 1440].map(phase=>{
                        wave.currentTime=wave.effect.getTiming().delay+phase;
                        const bounds=fill.getBoundingClientRect();
                        const fillStyle=getComputedStyle(fill);
                        return [(bounds.left-left)/width,bounds.width/width,fillStyle.opacity,fillStyle.visibility];
                    });
                })""")
                for phases, expected in zip(offsets, (.5, .25, .75)):
                    for offset, proportion, opacity, visibility in phases:
                        self.assertAlmostEqual(offset, 0, places=4)
                        # Firefox redondea los límites del SVG a fracciones de píxel.
                        self.assertAlmostEqual(proportion, expected, delta=.002)
                        # El relleno base permanece opaco y visible durante toda la onda.
                        self.assertEqual(opacity, '1')
                        self.assertEqual(visibility, 'visible')
                page.close()

    def test_motion_preference_recovers_across_tabs_of_the_same_session(self):
        context = self.browser.new_context()
        self.addCleanup(context.close)
        peer = context.new_page()
        page = context.new_page()
        for tab in (peer, page):
            tab.route('http://battery.test/', lambda route: route.fulfill(
                content_type='text/html', body='<main></main>'))
            tab.goto('http://battery.test/')
        page.evaluate("localStorage.setItem('ordenes-pro:bateria-sin-animaciones','1')")
        page.add_style_tag(path=STATIC / 'battery-widget.css')
        page.add_script_tag(path=STATIC / 'battery-widget.js')
        page.evaluate("""()=>{
            const widget=document.querySelector('main');
            BatteryWidget.render(widget,()=> '')({status:'evaluada',percent:85});
        }""")
        glow = page.locator('.equip-battery-glow').first
        self.assertEqual(glow.evaluate('n=>getComputedStyle(n).animationName'), 'none')
        peer.evaluate("localStorage.removeItem('ordenes-pro:bateria-sin-animaciones')")
        page.wait_for_function("""()=>document.querySelector('.equip-battery-glow')
            .getAnimations().some(a=>a.playState==='running'&&a.currentTime>0)""", timeout=2500)

    def test_many_order_widgets_run_and_recover_without_svg_collisions(self):
        page = self.page(1280, 'dark')
        page.add_style_tag(content='.equip-picker{display:grid!important;grid-template-columns:repeat(5,minmax(0,1fr))!important;max-height:470px;overflow:auto}')
        # Validación contextual: 0 % vacío sin relleno; segmentos activos con onda/pulso;
        # riesgo físico con contorno; crítico sin riesgo sin alerta perimetral.
        page.evaluate("""()=>{
            window.appendOrders=count=>{
                const values=[0,1,5,10,20,50,85,99,100,.1];
                for(let i=document.querySelectorAll('.equip-battery-widget').length;i<count;i++){
                    addBattery(values[i%values.length],i+1);
                }
            };
            window.sampleMotion=()=>[...document.querySelectorAll('.equip-battery-widget[data-battery-visible]')].map(node=>{
                const id=node.dataset.orderId;
                const tone=node.dataset.tone||'';
                const safety=node.hasAttribute('data-battery-safety');
                const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
                    || document.documentElement.hasAttribute('data-battery-motion-disabled');
                const fills=[...node.querySelectorAll('.equip-battery-level')]
                    .map(level=>Number(level.style.getPropertyValue('--battery-fill')||0));
                const hasFill=fills.some(value=>value>0);
                const visible=node.getClientRects().length>0;
                const caseAnim=node.querySelector('.equip-battery-case')?.getAnimations()[0];
                const glowRunning=[...node.querySelectorAll('.equip-battery-glow')]
                    .map(glow=>glow.getAnimations()[0])
                    .filter(animation=>animation&&animation.playState==='running'&&animation.currentTime>0);
                const outlineOn=!!(caseAnim&&caseAnim.playState==='running'&&caseAnim.currentTime>0);
                const glowOn=glowRunning.length>0;
                const glowTime=glowOn?Math.max(...glowRunning.map(animation=>animation.currentTime)):0;
                const caseTime=outlineOn?caseAnim.currentTime:0;
                let kind='unknown', ok=false, clock=0;
                if(reduced){
                    kind='reduced';
                    ok=visible&&!glowOn&&!outlineOn;
                }else if(tone==='pendiente'){
                    kind='pending';
                    ok=visible&&!hasFill&&!glowOn&&!outlineOn
                        &&node.getAnimations({subtree:true}).every(animation=>animation.playState!=='running');
                }else if(!hasFill){
                    // 0 %: indicador visible, vacío y sin animaciones de relleno.
                    kind='empty';
                    if(safety){
                        ok=visible&&!glowOn&&outlineOn&&fills.every(value=>value===0);
                        clock=caseTime;
                    }else{
                        ok=visible&&tone==='rojo'&&!glowOn&&!outlineOn&&fills.every(value=>value===0);
                    }
                }else if(safety){
                    kind='safety';
                    ok=visible&&glowOn&&outlineOn;
                    clock=Math.min(glowTime,caseTime);
                }else{
                    // Segmentos activos: animación interior; crítico sin riesgo sin contorno.
                    kind='filled';
                    ok=visible&&glowOn&&!outlineOn;
                    clock=glowTime;
                }
                return [id, ok?'ready':'wait', clock, kind];
            });
            window.motionReady=total=>sampleMotion().filter(([,state])=>state==='ready').length>=total;
            window.motionAdvanced=early=>{
                const now=Object.fromEntries(sampleMotion().map(([id,state,time,kind])=>[id,{state,time,kind}]));
                return Object.entries(early).every(([key,before])=>{
                    const current=now[key];
                    if(!current||current.state!=='ready')return false;
                    if(current.kind==='empty'||current.kind==='pending'||current.kind==='reduced')return true;
                    return current.time>before;
                });
            };
        }""")
        for total in (1, 5, 10, 25, 50):
            with self.subTest(total=total):
                page.evaluate('appendOrders', total)
                expected = min(total, 25)
                page.wait_for_function('total=>motionReady(total)', arg=expected)
                early = {key: time for key, state, time, kind in page.evaluate('sampleMotion()')[:expected]}
                page.wait_for_function('early=>motionAdvanced(early)', arg=early)
        # 0 % del lote: vacío, tono crítico y sin animación de relleno ni contorno.
        zero = page.evaluate("""()=>sampleMotion().filter(([,state,,kind])=>kind==='empty').map(([id,state,time,kind])=>{
            const node=document.querySelector('.equip-battery-widget[data-order-id="'+id+'"]');
            const fills=[...node.querySelectorAll('.equip-battery-level')]
                .map(level=>Number(level.style.getPropertyValue('--battery-fill')||0));
            return {id,state,kind,tone:node.dataset.tone,fills,
                glow:[...node.querySelectorAll('.equip-battery-glow')].map(g=>getComputedStyle(g).animationName),
                outline:getComputedStyle(node.querySelector('.equip-battery-case')).animationName};
        })""")
        self.assertTrue(zero)
        for item in zero:
            self.assertEqual(item['state'], 'ready')
            self.assertEqual(item['tone'], 'rojo')
            self.assertEqual(item['fills'], [0, 0, 0, 0, 0])
            self.assertEqual(item['glow'], ['none'] * 5)
            self.assertEqual(item['outline'], 'none')
        result = page.evaluate("""()=>{
            const widgets=[...document.querySelectorAll('.equip-battery-widget')];
            // Motor 7.0: sin defs SVG compartidos; cada indicador monta su propia carcasa HTML.
            const svgDefs=widgets.flatMap(widget=>[...widget.querySelectorAll('svg defs [id]')].map(node=>node.id));
            const segments=widgets.map(widget=>widget.querySelectorAll('.equip-battery-segment').length);
            const engines=widgets.every(widget=>widget.dataset.batteryEngine==='7.1');
            return [svgDefs.length,new Set(svgDefs).size,segments.every(count=>count===5),engines,widgets.length];
        }""")
        self.assertEqual(result[:4], [0, 0, True, True])
        self.assertGreaterEqual(result[4], 50)
        last = page.locator('.equip-battery-widget').last
        last.scroll_into_view_if_needed()
        page.wait_for_function("()=>sampleMotion().some(([id,state])=>id==='50'&&state==='ready')")
        page.locator('.equip-picker').evaluate('node=>node.scrollTop=0')
        page.wait_for_function("()=>sampleMotion().some(([id,state])=>id==='1'&&state==='ready')")
        first = page.locator('.equip-battery-widget').first
        first.evaluate("node=>node.paintBattery({status:'pendiente',percent:null,condition:'absent'})")
        self.assertIn('Batería no instalada', first.inner_text())
        self.assertNotIn('%', first.inner_text())
        self.assertEqual(first.evaluate('n=>n.getAnimations({subtree:true}).length'), 0)

    def test_only_visible_widgets_run_animations(self):
        page = self.page(390, 'dark')
        page.evaluate('()=>{for(let i=0;i<80;i++)addBattery(80,i)}')
        widgets = page.locator('.equip-battery-widget')
        first, last = widgets.first, widgets.last
        first.locator('[data-battery-filled]').first.wait_for(state='attached')
        page.wait_for_function('document.querySelector(".equip-battery-widget").hasAttribute("data-battery-visible")')
        states = lambda widget: widget.locator('.equip-battery-glow').evaluate_all(
            'nodes=>nodes.map(n=>[getComputedStyle(n).animationName,getComputedStyle(n).animationPlayState])')
        self.assertEqual(states(first)[:4], [['equip-battery-wave', 'running']] * 4)
        self.assertEqual(states(first)[4][0], 'none')
        page.evaluate("""()=>{
            Object.defineProperty(document,'hidden',{configurable:true,value:true});
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        self.assertEqual(states(first)[:4], [['equip-battery-wave', 'paused']] * 4)
        page.evaluate("""()=>{
            delete document.hidden;
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        self.assertEqual(states(last)[:4], [['equip-battery-wave', 'paused']] * 4)
        last.scroll_into_view_if_needed()
        page.wait_for_function("""()=>document.querySelector('.equip-picker').lastElementChild
            .querySelector('.equip-battery-widget').hasAttribute('data-battery-visible')""")
        self.assertEqual(states(last)[:4], [['equip-battery-wave', 'running']] * 4)
        self.assertEqual(states(first)[:4], [['equip-battery-wave', 'paused']] * 4)

    def test_reuse_preserves_geometry_ids_and_phase_without_unchanged_writes(self):
        page = self.page(1280, 'dark')
        page.evaluate('()=>{addBattery(85,1);addBattery(36,2)}')
        page.wait_for_function("""()=>document.querySelector('.equip-battery-glow').getAnimations()[0]?.currentTime>250""")
        result = page.evaluate("""()=>{
            const [trigger,other]=document.querySelectorAll('.equip-battery-trigger');
            const icon=trigger.querySelector('.equip-battery-icon');
            const glow=icon.querySelector('.equip-battery-glow'), original=glow.getAnimations()[0];
            const changes=new MutationObserver(()=>{});
            changes.observe(trigger,{subtree:true,childList:true,attributes:true});
            trigger.paintBattery({status:'evaluada',percent:85});
            const writes=changes.takeRecords().length;
            changes.disconnect();
            const start=original.currentTime;
            BatteryWidget.preserveMotion([trigger,other],()=>{
                const replacement=el('div',undefined,'equip-cards equip-picker');
                replacement.append(batteryIndicator({id:1,battery:record(85)},trigger),other);
                document.querySelector('.equip-picker').replaceWith(replacement);
            });
            const style=getComputedStyle(icon.querySelector('.equip-battery-case'));
            return {same:trigger.querySelector('.equip-battery-icon')===icon, writes, start,
                end:glow.getAnimations()[0].currentTime, segments:icon.querySelectorAll('.equip-battery-segment').length,
                filter:style.filter, caseAnimation:style.animationName, engine:trigger.dataset.batteryEngine};
        }""")
        self.assertTrue(result['same'])
        self.assertEqual(result['writes'], 0)
        # Firefox cuantiza currentTime al asignarlo mediante Web Animations.
        self.assertGreaterEqual(result['end'], result['start'] - 1)
        self.assertEqual(result['segments'], 5)
        self.assertEqual(result['engine'], '7.1')
        self.assertEqual(result['filter'], 'none')
        self.assertEqual(result['caseAnimation'], 'none')

    def test_safety_overrides_green_and_empty_values_are_neutral(self):
        page = self.page(390, 'dark')
        result = page.evaluate("""()=>{
            addBattery(100,1);addBattery(null,2);
            const [risk,empty]=document.querySelectorAll('.equip-battery-trigger');
            risk.paintBattery({status:'evaluada',percent:100,advanced:{hazards:['inflamacion']}});
            empty.paintBattery({status:'evaluada',percent:''});
            return [getComputedStyle(risk.querySelector('.equip-battery-icon')).color,
                getComputedStyle(risk.querySelector('.equip-battery-case')).animationName,
                getComputedStyle(risk.querySelector('.equip-battery-glow')).animationName,
                risk.querySelector('.equip-battery-percent').textContent,
                risk.querySelector('.equip-battery-title').textContent,
                risk.querySelector('.equip-battery-condition').textContent,
                empty.dataset.tone,empty.querySelector('.equip-battery-percent').hidden,
                BatteryWidget.basisPoints('25,5'),BatteryWidget.basisPoints('25.5')];
        }""")
        self.assertEqual(result, [COLORS['dark'][4], 'equip-battery-outline-pulse', 'equip-battery-wave',
            '100 %', 'Riesgo crítico', 'Excelente', 'pendiente', True, 2550, 2550])
        self.assertEqual(page.evaluate("""()=>{
            const risk=document.querySelector('.equip-battery-trigger');
            const caseStyle=getComputedStyle(risk.querySelector('.equip-battery-case'));
            return [getComputedStyle(risk.querySelector('.equip-battery-title')).color,
                caseStyle.borderTopColor || caseStyle.borderColor,
                getComputedStyle(risk.querySelector('.equip-battery-percent')).color,
                getComputedStyle(risk.querySelector('.equip-battery-wear')).color,
                getComputedStyle(risk.querySelector('.equip-battery-condition')).color];
        }"""), [COLORS['dark'][0], COLORS['dark'][0], COLORS['dark'][4], COLORS['dark'][4], COLORS['dark'][4]])
        page.evaluate("""()=>document.querySelector('.equip-battery-trigger')
            .paintBattery({status:'evaluada',percent:31.78,safety:true})""")
        page.wait_for_function("""()=>{
            const outline=document.querySelector('.equip-battery-case');
            const glow=document.querySelector('.equip-battery-glow');
            const pulse=outline.getAnimations()[0];
            const wave=glow.getAnimations()[0];
            return pulse?.playState==='running' && pulse.currentTime>0 &&
                Number(getComputedStyle(outline).opacity)<1 &&
                wave?.playState==='running' && wave.currentTime>0;
        }""")
        self.assertEqual(page.locator('.equip-battery-percent').first.inner_text(), '31,78 %')
        self.assertEqual(page.locator('.equip-battery-wear').first.inner_text(), 'Desgaste: 68,22 %')
        self.assertEqual(page.locator('.equip-battery-glow').first.evaluate(
            'node=>getComputedStyle(node).animationName'), 'equip-battery-inner-pulse')
        page.emulate_media(reduced_motion='reduce')
        self.assertEqual(page.locator('.equip-battery-case').first.evaluate(
            'node=>getComputedStyle(node).animationName'), 'none')
        self.assertEqual(page.locator('.equip-battery-glow').first.evaluate(
            'node=>getComputedStyle(node).animationName'), 'none')

    # Diferencia real entre fotogramas capturados: (píxeles que cambian de forma perceptible, cambio máximo).
    DIFF = """async shots=>{
        const frames=[];
        for(const shot of shots){
            const image=new Image();image.src='data:image/png;base64,'+shot;await image.decode();
            const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;
            const context=canvas.getContext('2d',{willReadFrequently:true});context.drawImage(image,0,0);
            frames.push(context.getImageData(0,0,image.width,image.height).data);
        }
        let changed=0,peak=0;
        for(let i=0;i<frames[0].length;i+=4){
            const lights=frames.map(f=>.3*f[i]+.59*f[i+1]+.11*f[i+2]),delta=Math.max(...lights)-Math.min(...lights);
            if(delta>=12)changed++;
            peak=Math.max(peak,delta);
        }
        return [changed,peak];
    }"""

    def frames(self, page, locator, count=12, gap=220):
        import base64
        shots = []
        for _ in range(count):
            shots.append(base64.b64encode(locator.screenshot(animations='allow')).decode())
            page.wait_for_timeout(gap)
        return page.evaluate(self.DIFF, shots)

    def test_rendered_frames_really_change_at_every_health_level(self):
        """7.1: no basta con que exista una animación CSS; los píxeles deben cambiar de forma perceptible."""
        for theme in ('dark', 'light'):
            page = self.page(390, theme)
            # El relleno se asienta sin transición para medir solo la luz.
            page.add_style_tag(content='.equip-battery-level,.equip-battery-light{transition:none!important}')
            # Mínimo de píxeles según los segmentos activos: 57 era el valor defectuoso con 62,1 %.
            for percent, minimum in ((100, 250), (90, 250), (85, 200), (75, 200), (62.1, 150), (50, 100), (40, 90), (25, 35), (10, 12), (0, 0)):
                with self.subTest(theme=theme, percent=percent):
                    page.evaluate("value=>{document.querySelector('.equip-picker').replaceChildren();addBattery(value,1);}", percent)
                    icon = page.locator('.equip-battery-icon')
                    page.wait_for_function("document.querySelector('.equip-battery-widget').hasAttribute('data-battery-visible')")
                    page.wait_for_timeout(700)
                    changed, peak = self.frames(page, icon)
                    if percent == 0:
                        self.assertEqual((changed, peak), (0, 0))
                        self.assertEqual(page.locator('[data-battery-filled]').count(), 0)
                    else:
                        self.assertGreaterEqual(changed, minimum)
                        self.assertGreaterEqual(peak, 25)
                        self.assertEqual(page.locator('.equip-battery-level[data-battery-filled]').count(),
                                         -(-int(percent * 100) // 2000))

    def test_pending_battery_never_paints_motion(self):
        page = self.page(390, 'dark')
        page.evaluate('()=>addBattery(null,1)')
        page.wait_for_timeout(500)
        self.assertEqual(self.frames(page, page.locator('.equip-battery-icon'), 5), [0, 0])
        self.assertTrue(page.locator('.equip-battery-percent').is_hidden())

    def test_amber_motion_survives_every_lifecycle_change(self):
        """Caso informado (62,1 % amarillo): abrir, cambiar de orden, actualizar, cerrar y reabrir, sin animaciones duplicadas."""
        page = self.page(1280, 'dark')
        page.evaluate("()=>{const host=document.createElement('dialog');host.id='sheet';document.body.append(host);addBattery(62.1,1);}")
        moving = """async()=>{
            const node=document.querySelector('.equip-battery-widget');
            const live=()=>node.getAnimations({subtree:true}).filter(a=>a.effect.target.classList.contains('equip-battery-glow'));
            const deadline=performance.now()+4000;
            for(;;){
                const before=live().map(a=>a.currentTime);
                await new Promise(resolve=>setTimeout(resolve,300));
                const after=live();
                if(after.length===4&&after.every((a,i)=>a.currentTime>before[i]))return after.length;
                if(performance.now()>deadline)return -after.length;
            }
        }"""
        steps = (
            ('abrir', '()=>{}'),
            ('actualizar ficha', "()=>{const t=document.querySelector('.equip-battery-trigger');BatteryWidget.preserveMotion([t],()=>{const r=el('div',undefined,'equip-cards equip-picker');r.append(batteryIndicator({id:1,battery:record(62.1)},t));document.querySelector('.equip-picker').replaceWith(r);});}"),
            ('cambiar porcentaje', "()=>document.querySelector('.equip-battery-trigger').paintBattery(record(75))"),
            ('pendiente y evaluada', "()=>{const t=document.querySelector('.equip-battery-trigger');t.paintBattery(record(null));t.paintBattery(record(62.1));}"),
            ('vaciar y volver', "()=>{const t=document.querySelector('.equip-battery-trigger');t.paintBattery(record(0));t.paintBattery(record(62.1));}"),
            ('cambiar de orden', "()=>{document.querySelector('.equip-picker').replaceChildren();addBattery(62.1,2);}"),
            ('mover a un diálogo', "()=>{const s=document.querySelector('#sheet');s.append(document.querySelector('.equip-picker'));s.showModal();}"),
            ('cerrar', "()=>document.querySelector('#sheet').close()"),
            ('reabrir', "()=>document.querySelector('#sheet').showModal()"),
            ('volver a la ventana sin visibilitychange', "()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));delete document.hidden;window.dispatchEvent(new Event('focus'));}"),
        )
        for label, action in steps:
            with self.subTest(step=label):
                page.evaluate(action)
                if label != 'cerrar':
                    self.assertEqual(page.evaluate(moving), 4)
        changed, peak = self.frames(page, page.locator('.equip-battery-icon'))
        self.assertGreaterEqual(changed, 150)

    def test_many_batteries_of_every_tone_paint_at_once(self):
        page = self.page(1280, 'dark')
        page.evaluate('()=>[100,85,62.1,50,25,62.1,75,90,40,10].forEach((value,i)=>addBattery(value,i))')
        page.wait_for_timeout(900)
        icons = page.locator('.equip-battery-icon')
        for index in range(icons.count()):
            with self.subTest(index=index):
                icons.nth(index).scroll_into_view_if_needed()
                changed, peak = self.frames(page, icons.nth(index), 8, 260)
                self.assertGreaterEqual(changed, 12)
                self.assertGreaterEqual(peak, 25)

    def test_health_wear_percent_and_tone_stay_synchronized(self):
        page = self.page(768, 'dark', 'reduce')
        page.evaluate('()=>{addBattery(85,1)}')
        widget = page.locator('.equip-battery-widget')
        self.assertEqual(widget.get_attribute('data-battery-engine'), '7.1')
        self.assertEqual(page.evaluate('BatteryWidget.version'), '7.1')
        result = page.evaluate("""()=>{
            const node=document.querySelector('.equip-battery-widget');
            const paint=node.paintBattery;
            const samples=[];
            for(const value of [100, 85, 45, 31.78, 0]){
              paint({status:'evaluada',percent:value});
              samples.push({
                tone:node.dataset.tone,
                percent:node.querySelector('.equip-battery-percent').textContent,
                wear:node.querySelector('.equip-battery-wear').textContent,
                condition:node.querySelector('.equip-battery-condition').textContent,
                colors:[
                  getComputedStyle(node.querySelector('.equip-battery-percent')).color,
                  getComputedStyle(node.querySelector('.equip-battery-wear')).color,
                  getComputedStyle(node.querySelector('.equip-battery-condition')).color,
                  getComputedStyle(node.querySelector('.equip-battery-icon')).color,
                ],
                fills:[...node.querySelectorAll('.equip-battery-level')].map(level=>
                  Number(level.style.getPropertyValue('--battery-fill'))),
                label:node.getAttribute('aria-label'),
              });
            }
            return samples;
        }""")
        expected = [
            ('esmeralda', '100 %', 'Desgaste: 0 %', 'Excelente', [1, 1, 1, 1, 1]),
            ('verde', '85 %', 'Desgaste: 15 %', 'Buen estado', [1, 1, 1, 1, .25]),
            ('naranja', '45 %', 'Desgaste: 55 %', 'Desgaste elevado', [1, 1, .25, 0, 0]),
            ('rojo', '31,78 %', 'Desgaste: 68,22 %', 'Estado crítico', [1, .589, 0, 0, 0]),
            ('rojo', '0 %', 'Desgaste: 100 %', 'Estado crítico', [0, 0, 0, 0, 0]),
        ]
        for sample, (tone, percent, wear, condition, fills) in zip(result, expected):
            self.assertEqual(sample['tone'], tone)
            self.assertEqual(sample['percent'], percent)
            self.assertEqual(sample['wear'], wear)
            self.assertEqual(sample['condition'], condition)
            self.assertEqual(sample['colors'][0], sample['colors'][1])
            self.assertEqual(sample['colors'][0], sample['colors'][2])
            self.assertEqual(sample['colors'][0], sample['colors'][3])
            for actual, want in zip(sample['fills'], fills):
                self.assertAlmostEqual(actual, want, places=3)
            self.assertIn(condition, sample['label'])
            self.assertIn(percent.replace(' %', ''), sample['label'])
