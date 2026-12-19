"""Paused village buy/sell/barter panel."""
from ursina import Entity, Text, Button, Func, camera, color, destroy, mouse
from blocks.block_definitions import ITEM_IRON_ID
from systems import sounds
from ui import localization as loc

overlay = None
person = None
_was_enabled = False
_rows = []
_balance = None
_status = None


def open(target):
    global overlay, person, _was_enabled, _balance, _status
    import player.player_controller as pc
    from entities import villagers
    from systems import actions
    if overlay is not None:
        return
    actions.cancel()
    sounds.play('trade/hello')
    person = target
    _was_enabled = bool(pc.player and pc.player.enabled)
    if pc.player is not None:
        pc.player.enabled = False
    mouse.locked = False
    overlay = Entity(parent=camera.ui, z=-4)
    Button(parent=overlay, scale=(4, 2), z=.2, color=color.rgba32(6, 11, 21, 230))
    Entity(parent=overlay, model='quad', scale=(1.38, .79), z=.1, color=color.rgb32(32, 39, 51))
    Text(parent=overlay, text=target.name+' · '+loc.t('villager_role.'+target.role), origin=(0, 0), y=.31, scale=1.3)
    _balance = Text(parent=overlay, origin=(0, 0), y=.24, scale=.85)
    Text(parent=overlay, text=loc.t('trade_columns'), origin=(0, 0), y=.17, scale=.8)
    for index, offer in enumerate(villagers.OFFERS[target.role]):
        text = ' + '.join(f'{n} {loc.content_name(iid)}' for iid, n in offer.give)
        text += '  =  '+' + '.join(f'{n} {loc.content_name(iid)}' for iid, n in offer.receive)
        button = Button(parent=overlay, text=text, scale=(1.20, .07), y=.085-index*.085,
                        text_size=.75, on_click=Func(exchange, index))
        _rows.append(button)
    _status = Text(parent=overlay, origin=(0, 0), y=-.28, scale=.78)
    Button(parent=overlay, text=loc.t('close'), scale=(.26, .05), y=-.34, on_click=close)
    from ui.materials import skin
    skin(overlay)
    refresh()


def refresh():
    from entities import villagers
    from systems import gameplay as gp
    amount = loc.t('unlimited') if gp.infinite_resources() else str(gp.quantity(ITEM_IRON_ID))
    _balance.text = loc.t('trade_iron', amount=amount)
    for i, row in enumerate(_rows):
        row.disabled = not villagers.can_trade(person, i)
        row.color = color.rgb32(48, 109, 85) if not row.disabled else color.rgb32(70, 68, 75)


def exchange(index):
    from entities import villagers
    success = villagers.trade(person, index)
    sounds.play('trade/success' if success else 'trade/fail')
    _status.text = loc.t('trade_done' if success else 'trade_missing')
    refresh()


def close(resume=True):
    global overlay, person, _balance, _status
    if overlay is None:
        return
    destroy(overlay)
    overlay = person = _balance = _status = None
    _rows.clear()
    if resume:
        import player.player_controller as pc
        import world.world as w
        if pc.player is not None and w.current_mode == 'game':
            pc.player.enabled = _was_enabled
            mouse.locked = _was_enabled
