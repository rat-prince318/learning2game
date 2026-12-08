// The same plate and the same manuscript cue serve both dialogue languages.
const plate = [
  'startled', 'uneasy', 'steady',
  'pleading', 'farewell', 'joy',
  'shielding', 'weeping', 'shaken',
];

const performances = {
  7: {
    '墨麟': {
      initial: 'startled',
      changes: [
        ['我、我是', 'uneasy'],
        ['我不知道。但我想知道', 'steady'],
      ],
    },
  },
  8: {
    '宫道\u00b7龙警察盘问': {initial:'uneasy'},
    '宫殿门前': {
      initial:'steady',
      changes:[['（嘴唇动了动，眼眶有点红', 'pleading']],
    },
    '墨麟': {
      initial:'shielding',
      changes:[['他回头看灰冠，眼泪从竖瞳里滚出来', 'weeping']],
    },
    '救治': {initial:'shaken'},
    '带妹妹回家': {initial:'farewell'},
    '允许妹妹留下': {initial:'joy'},
  },
};

const byChapter = new WeakMap();

export function molinExpression(chapter, event) {
  if (event.speaker !== '墨麟') return null;
  if (!byChapter.has(chapter)) {
    const cues = new Map();
    let scene, pose;
    for (const beat of chapter.events) {
      if (beat.kind === 'scene') {
        scene = performances[chapter.number]?.[beat.title];
        pose = scene?.initial ?? 'steady';
      } else if (beat.kind === 'line' && (!beat.speaker || beat.speaker === '墨麟')) {
        const change = scene?.changes?.find(([text]) => beat.text.startsWith(text));
        if (change) pose = change[1];
        if (beat.speaker === '墨麟') cues.set(beat.line, pose);
      }
    }
    byChapter.set(chapter, cues);
  }
  return byChapter.get(chapter).get(event.line) ?? 'steady';
}

export function showMolinPortrait(node, pose) {
  const index = plate.indexOf(pose);
  node.dataset.expression = pose;
  node.style.backgroundImage = 'url("' + new URL('./stage-art/molin-portraits.webp', import.meta.url).href + '")';
  node.style.backgroundSize = '300% 300%';
  node.style.backgroundPosition = (index % 3) * 50 + '% ' + Math.floor(index / 3) * 50 + '%';
}
