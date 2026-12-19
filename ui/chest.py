"""Chest and backpack transfers; clicks move one item, Shift moves a stack."""
from ursina import Entity, Text, Button, Func, camera, color, destroy, mouse, held_keys
from blocks.block_definitions import SELECTABLE_IDS
from systems import sounds
from ui import localization as loc

overlay = None
position = None
_was_enabled = False
_pages = [0, 0]
_rows = [[], []]
_page_labels = []
_ids = []
_status = None
ROWS = 8


def open(pos):
    global overlay, position, _was_enabled, _status
    import player.player_controller as pc
    from systems import actions
    if overlay is not None:
        close()
    actions.cancel()
    sounds.play('chest/open')
    position = tuple(pos)
    _was_enabled = bool(pc.player and pc.player.enabled)
    if pc.player is not None:
        pc.player.enabled = False
    mouse.locked = False
    overlay = Entity(parent=camera.ui, z=-4)
    Button(parent=overlay, scale=(4, 2), z=.2, color=color.rgba32(6, 11, 21, 230), on_click=close)
    Entity(parent=overlay, model='quad', scale=(1.48, .86), z=.1, color=color.rgb32(39, 43, 54))
    Text(parent=overlay, text=loc.t('chest_title'), origin=(0, 0), y=.35, scale=1.4)
    Text(parent=overlay, text=loc.t('chest_hint'), origin=(0, 0), y=.29, scale=.72)
    _pages[:] = [0, 0]
    _rows[:] = [[], []]
    _page_labels.clear()
    for side, x in enumerate((-.36, .36)):
        Text(parent=overlay, text=loc.t('chest_items' if side == 0 else 'chest_backpack'),
             origin=(0, 0), x=x, y=.23, scale=.95)
        for row in range(ROWS):
            _rows[side].append(Button(parent=overlay, text='', scale=(.67, .047),
                position=(x, .172-row*.052), text_size=.66, on_click=Func(transfer, side, row)))
        for delta in (-1, 1):
            Button(parent=overlay, text='‹' if delta < 0 else '›', scale=(.08, .04),
                   position=(x+delta*.23, -.265), on_click=Func(page, side, delta))
        _page_labels.append(Text(parent=overlay, x=x, y=-.265, origin=(0, 0), scale=.8))
    _status = Text(parent=overlay, origin=(0, 0), y=-.32, scale=.75)
    Button(parent=overlay, text=loc.t('chest_take_all'), position=(-.40, -.38), scale=(.30, .05), on_click=take_all)
    Button(parent=overlay, text=loc.t('chest_store_selected'), position=(0, -.38), scale=(.42, .05), on_click=store_selected)
    Button(parent=overlay, text=loc.t('close'), position=(.40, -.38), scale=(.30, .05), on_click=close)
    from ui.materials import skin
    skin(overlay)
    refresh()


def refresh():
    from systems import storage, gameplay as gp
    import world.world as w
    slots = storage.contents(position)
    _ids[:] = [iid for iid in SELECTABLE_IDS if not gp.finite_inventory() or gp.quantity(iid) > 0]
    if w.selected_block in _ids:
        _ids.remove(w.selected_block)
        _ids.insert(0, w.selected_block)
    for side, items in enumerate((slots, _ids)):
        pages = max(1, (len(items)+ROWS-1)//ROWS)
        _pages[side] = max(0, min(pages-1, _pages[side]))
        _page_labels[side].text = f'{_pages[side]+1} / {pages}'
        for row, button in enumerate(_rows[side]):
            index = _pages[side]*ROWS+row
            button.disabled = index >= len(items)
            if button.disabled:
                button.text = '—'
                continue
            iid = items[index]['iid'] if side == 0 else items[index]
            count = str(items[index]['count']) if side == 0 else str(gp.quantity(iid)) if gp.finite_inventory() else '∞'
            button.text = count+' × '+loc.content_name(iid)
    _status.text = loc.t('chest_capacity', used=len(slots), maximum=storage.CAPACITY)


def page(side, delta):
    _pages[side] += delta
    refresh()


def transfer(side, row):
    from systems import storage
    index = _pages[side]*ROWS+row
    count = storage.STACK_SIZE if held_keys['left shift'] or held_keys['right shift'] else 1
    if side == 0:
        moved = storage.withdraw(position, index, count)
    else:
        moved = storage.deposit(position, _ids[index], count) if index < len(_ids) else 0
    refresh()
    sounds.play('inventory/transfer' if moved and count > 1 else 'inventory/move' if moved else 'ui/error')
    if not moved:
        _status.text = loc.t('chest_transfer_failed')


def take_all():
    from systems import storage
    moved = False
    while storage.contents(position):
        if not storage.withdraw(position, 0, storage.STACK_SIZE):
            break
        moved = True
    if moved:
        sounds.play('inventory/transfer')
    refresh()


def store_selected():
    import world.world as w
    from systems import storage
    moved = storage.deposit(position, w.selected_block, storage.STACK_SIZE)
    sounds.play('inventory/transfer' if moved else 'ui/error')
    refresh()
    if not moved:
        _status.text = loc.t('chest_transfer_failed')


def close(resume=True, close_lid=True):
    global overlay, position, _status
    if overlay is None:
        return
    pos = position
    destroy(overlay)
    overlay = position = _status = None
    if close_lid:
        from systems import storage
        storage.close_chest(pos)
        sounds.play('chest/close')
    if resume:
        import player.player_controller as pc
        import world.world as w
        if pc.player is not None and w.current_mode == 'game':
            pc.player.enabled = _was_enabled
            mouse.locked = _was_enabled
