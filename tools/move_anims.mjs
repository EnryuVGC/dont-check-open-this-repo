/*
Convert Pokémon Showdown's move animations into data for the bot's battle clips
(hexa's gamedata/move_anims.json, drawn by its modules/clip_draw.py).

Showdown's animations are functions that push jQuery animations at a scene. This
runs each one against a scene that only records, for the attacker in the near
place (the player's) and in the far one (the opponent's), and writes out the
keyframes. src/battle-animations-moves.ts is CC0, src/battle-animations.ts MIT.

Usage: node tools/move_anims.mjs <pokemon-showdown-client src folder> <bot moves.json> <output.json>
Needs Node 22.13 or newer.

Output: {move id: {near: clip, far: clip}}, or {move id: another move's id} when
both look the same. A clip:
    dur, hit   milliseconds: its length, and when the target is hit
    bg         [start, length, opacity, "#rrggbb" or an image repo key]
    shake      track of [y] for the battlefield
    near, far  track of each pokemon; w and h are in native sprite pixels drawn
    fx         [picture (battle/fx/<name>), track]
A track is [first values, [start, end, values, easings], ...]. Values are
[xq, xd, yq, yd, w, h, opacity]: x is xq of the way from the near pokemon's centre
to the far one's, plus xd pixels (y the same way). Easings are one letter per
[x, y, w, h, opacity].
*/
import fs from 'fs';
import path from 'path';
import {stripTypeScriptTypes} from 'module';

const [src, movesPath, outPath] = process.argv.slice(2);
const engine = fs.readFileSync(path.join(src, 'battle-animations.ts'), 'utf8');
const movesSrc = fs.readFileSync(path.join(src, 'battle-animations-moves.ts'), 'utf8');

const between = (s, a, b) => { const i = s.indexOf(a); return s.slice(i, b ? s.indexOf(b, i) : undefined); };
const tables = stripTypeScriptTypes(
	between(engine, 'const BattleEffects:', '(() => {') + between(engine, 'export const BattleOtherAnims') +
	'\n' + movesSrc.slice(movesSrc.indexOf('export const BattleMoveAnims'))
).replace(/export const/g, 'const');
const {BattleEffects, BattleMoveAnims} = new Function('$', 'window', 'Config',
	tables + ';return {BattleEffects, BattleMoveAnims}')(() => {}, {}, {routes: {client: ''}});
// Showdown's own posT (which easing goes with which transition) and animateEffect.
const method = (from, to) => between(engine, '\n\t' + from, to);
const Base = new Function(stripTypeScriptTypes(
	'class Base {' + method('posT(loc', '\n\n\twaitFor') + method('animateEffect(', '\n\tbackgroundEffect') + '}'
).replace(/BattleEffects\[effect\]/g, 'null') + ';return Base')();

// Where a standard pokemon stands, only to tell up from down for jumps.
const NEAR = [226, 380], FAR = [526, 190];
const FX_SCALE = 1.35; // our battlefield is bigger than Showdown's
const EASE = {linear: 'l', swing: 's', ballisticUp: 'u', ballisticDown: 'd', quadUp: 'o', quadDown: 'i'};
const PROPS = ['xq', 'xd', 'yq', 'yd', 'width', 'height', 'opacity'];

class Scene extends Base {
	pos(loc, obj) {
		const l = {x: 0, y: 0, z: 0, scale: 1, opacity: 1, ...loc};
		const xscale = l.xscale ?? l.scale, yscale = l.yscale ?? l.scale;
		const q = l.z / 200, sprite = obj.gen === 5;
		const scale = Math.max(0.1, sprite ? 3 - q : (1.5 - q / 2) * FX_SCALE); // sprites: 3x near, 2x far
		const offset = (sprite ? 2 - q : 1.5 - q / 2) * FX_SCALE;
		const p = {
			xq: q, xd: l.x * offset, yq: q, yd: -l.y * offset,
			width: obj.w * scale * xscale, height: obj.h * scale * yscale, opacity: l.opacity,
		};
		p.left = NEAR[0] + (FAR[0] - NEAR[0]) * q + p.xd - p.width / 2;
		p.top = NEAR[1] + (FAR[1] - NEAR[1]) * q + p.yd - p.height / 2;
		return p;
	}
	posT(loc, obj, transition, oldLoc) {
		const t = super.posT(loc, obj, transition, oldLoc), p = this.pos(loc, obj);
		return {
			...p, ease: [t.left[1], t.top[1], t.width[1], t.height[1], t.opacity[1]].map(e => EASE[e]).join(''),
		};
	}
}

class El {
	constructor() { this.t = 0; this.first = {}; this.steps = []; }
	css(p) {
		if (this.steps.length) this.steps.push([this.t, this.t, p]);
		else this.first = {...this.first, ...p};
		return this;
	}
	delay(t) { this.t += t || 0; return this; }
	animate(p, d = 400) { this.steps.push([this.t, this.t + d, p]); this.t += d; return this; }
	queue() { return this.steps; }
	track(props = PROPS) {
		let now = {...this.first};
		// Two moves (Matcha Gotcha, Spin Out) have a coordinate that is NaN: it stays where it was.
		const values = p => props.map(k => +(Number.isFinite(p[k]) ? p[k] : last[k] ?? 0).toFixed(3));
		let last = {};
		const out = [values(now)];
		for (const [a, b, p] of this.steps) {
			last = now;
			now = {...now, ...Object.fromEntries(Object.entries(p).filter(([, v]) => !Number.isNaN(v)))};
			out.push([Math.round(a), Math.round(b), values(now), p.ease || 'sssss']);
		}
		return out;
	}
}

const BACKGROUNDS = {
	'weather-sunnyday': 'battle/effects/sun', 'weather-raindance': 'battle/effects/rain',
	'weather-hail': 'battle/effects/hail', 'weather-trickroom': 'battle/effects/trick-room',
	'weather-psychicterrain': 'battle/effects/psychic-terrain',
	'weather-electricterrain': 'battle/effects/electric-terrain',
	'bg-earthycave': 'battle/backgrounds/earthy-cave', 'bg-icecave': 'battle/backgrounds/ice-cave',
};
function background(css) {
	const picture = /([a-z0-9-]+)\.(?:jpg|png)/.exec(css);
	if (picture) return BACKGROUNDS[picture[1]] || '#0b0b28'; // bg-space
	return /#[0-9a-fA-F]{6}/.exec(css)[0].toLowerCase();
}

function record(id, attackerNear) {
	const scene = new Scene();
	const fx = [], bg = [];
	let near, far; // eslint-disable-line prefer-const
	const ground = new El();
	ground.first = {top: -90};
	Object.assign(scene, {
		timeOffset: 0, acceleration: 1, animating: true, gen: 5, activeCount: 1,
		battle: {gen: 5, gameType: 'singles'}, $bg: ground,
		waitFor() {}, wait(t) { this.timeOffset += t; },
		showEffect(effect, start, end, transition, after) {
			const data = typeof effect === 'string' ? BattleEffects[effect] : effect;
			if (!data) throw new Error(`no effect ${effect}`);
			const sprite = data === near?.sp ? '@near' : data === far?.sp ? '@far' : null;
			const key = Object.keys(BattleEffects).find(k => BattleEffects[k] === data);
			const name = sprite || (data.url ? data.url.split('/').pop().replace('.png', '') : key);
			const el = new El();
			fx.push([name.replace(/^rocks?[12]?$/, 'rock3'), el]);
			return this.animateEffect(el, data, {...start}, {...end}, transition, after);
		},
		backgroundEffect(css, length, opacity = 1, delay = 0) {
			bg.push([Math.round(delay + this.timeOffset), length, opacity, background(css)]);
		},
	});
	const mon = isNear => {
		const sp = {gen: 5, w: 1, h: 1}, $el = new El(), side = isNear ? -1 : 1;
		const m = {x: 0, y: 0, z: isNear ? 0 : 200, isFrontSprite: !isNear, sp, $el, scene};
		m.behind = v => m.z + side * v;
		m.behindx = m.leftof = v => m.x + side * v;
		m.behindy = v => m.y - side * v;
		m.delay = t => { $el.delay(t); return m; };
		m.anim = (end, transition) => {
			end = {x: m.x, y: m.y, z: m.z, scale: 1, opacity: 1, time: 500, ...end};
			$el.animate(scene.posT(end, sp, transition, m), end.time);
			return m;
		};
		$el.first = scene.pos({z: m.z}, sp);
		return m;
	};
	near = mon(true);
	far = mon(false);
	BattleMoveAnims[id].anim(scene, attackerNear ? [near, far] : [far, near]);
	const dur = Math.max(...fx.map(f => f[1].t), near.$el.t, far.$el.t, ground.t, ...bg.map(b => b[0] + b[1] + 250));
	// The target is hit as the last effect lands (an effect ends with up to 200 ms of fading).
	const hit = fx.length ? Math.max(...fx.map(f => f[1].t)) - 200 : dur * 0.6;
	return {
		dur: Math.round(dur), hit: Math.round(Math.max(150, hit)), bg,
		shake: ground.steps.length ? ground.track(['top']).map(s => s.length === 1 ? [s[0] + 90] : [s[0], s[1], [s[2][0] + 90], 'l']) : null,
		near: near.$el.steps.length ? near.$el.track() : null,
		far: far.$el.steps.length ? far.$el.track() : null,
		fx: fx.map(([name, el]) => [name, el.track()]),
	};
}

// A move Showdown has no animation for (or an empty one) plays one of its type.
const FALLBACK = {
	normal: ['bodyslam', 'hypervoice'], fire: ['flamewheel', 'flamethrower'], water: ['aquajet', 'hydropump'],
	electric: ['wildcharge', 'thunderbolt'], grass: ['leafblade', 'energyball'], ice: ['icepunch', 'icebeam'],
	fighting: ['closecombat', 'aurasphere'], poison: ['poisonjab', 'sludgebomb'], ground: ['earthquake', 'earthpower'],
	flying: ['bravebird', 'airslash'], psychic: ['zenheadbutt', 'psychic'], bug: ['xscissor', 'bugbuzz'],
	rock: ['rockslide', 'powergem'], ghost: ['shadowclaw', 'shadowball'], dragon: ['dragonclaw', 'dragonpulse'],
	dark: ['crunch', 'darkpulse'], steel: ['ironhead', 'flashcannon'], fairy: ['playrough', 'moonblast'],
};
const toID = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
const all = Object.values(JSON.parse(fs.readFileSync(movesPath, 'utf8')));
const out = {}, seen = new Map(), fallbacks = [];
function add(id, source) {
	const clip = {near: record(source, true), far: record(source, false)};
	if (!clip.near.dur) return false; // Light Screen: Showdown draws the screen, not the move
	const json = JSON.stringify(clip);
	if (seen.has(json)) out[id] = seen.get(json);
	else { out[id] = clip; seen.set(json, id); }
	return true;
}
for (const move of [...all].sort((a, b) => a.id - b.id)) {
	const id = toID(move.name);
	if (out[id]) continue; // listed twice
	const base = id.replace(/(physical|special)$/, '');
	const source = [id, base].find(k => BattleMoveAnims[k]);
	try {
		if (source && add(id, source)) continue;
	} catch (e) { console.log(`${id}: ${e.message}`); }
	const status = move.damage_class === 'status';
	const spare = status ? 'cosmicpower' : FALLBACK[move.type][move.damage_class === 'physical' ? 0 : 1];
	add(id, spare);
	fallbacks.push(`${id}=${spare}`);
}
fs.writeFileSync(outPath, '{\n' + Object.keys(out).sort().map(k => `${JSON.stringify(k)}:${JSON.stringify(out[k])}`).join(',\n') + '\n}\n');
console.log(`${Object.keys(out).length} moves, ${seen.size} different animations, ${fallbacks.length} by type: ${fallbacks.join(' ')}`);
