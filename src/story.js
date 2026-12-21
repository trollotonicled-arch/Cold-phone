// The script. Eli's "me" thread is the voice in charge; the notes are the voice underneath.
export const DATE = 'Thursday 12 March';
export const LOCK = [
  { icon: 'k', title: 'Mum', text: '214 missed calls' }, { icon: 'm', title: 'Mum', text: 'eli love please just tell me where you are' }, { icon: 'm', title: 'Eli (Me)', text: 'it unlocks for your face. try it' },
];
// each line: string = incoming; {me, opts:[{t, then:[...]}]} = your reply choices
export const TALK = {
  0: ['rowan', 'its you isnt it. it opened for your face', { opts: [{ t: 'who is this', then: ['its eli', 'dont call mum yet'] }, { t: 'eli??', then: ['yeah', 'dont call mum yet'] }] }, 'youre in my room. on my bed', 'i was lying right there filming when i got it wrong. it kept me', 'so listen. film the room. wardrobe, window, hall. learn it. this one is the real one', 'when you know it, lie back down'],
  1: ['ok. from here it might not be the same room', 'if its the same: lie down', 'if ANYTHING is different: go out the door. the phone counts too', '8 in a row and it lets you out. dont stop recording'],
  2: ['good', 'thats how i did it too', { opts: [{ t: 'where are you', then: ['close'] }, { t: 'how long were you in here', then: ['its still 3 oclock'] }] }],
  3: ['its getting dark. thats normal. thats not one of them', { opts: [{ t: 'its 3 in the afternoon', then: ['yeah', 'its always 3 in the afternoon'] }, { t: 'what happened to you', then: ['i stayed when i should have left'] }] }],
  4: ['halfway', 'it wont send you all the way back now', 'go slower on the corners. i cant see the corners'],
  5: ['you film so steady. better than me', { opts: [{ t: 'why do you need to see the corners', then: ['so i can help you', 'keep recording'] }, { t: 'youre watching this?', then: ['of course', 'keep recording'] }] }],
  6: ['use the light', 'mum used to check the wardrobe for us. remember', 'i remember. i have all her messages'],
  7: ['one more', 'you look tired. turn it round so i can see your face', { opts: [{ t: 'youre not eli', then: ['one more rowan'] }, { t: 'no', then: ['ok', 'one more'] }] }],
};
export const FAIL = {
  stay: ['it was different', 'you stayed', 'it got a good look at you'], leave: ['that one was real', 'you walked out of the real one'], again: { 0: 'again. from the start', 4: 'again. from halfway' },
};
export const STOP = [['dont do that', 'i cant see when you do that'], ['rowan', 'leave it on'], ['LEAVE IT ON']];
export const NOTES = (g) => [
  { pin: true, title: 'how to leave', date: '11 April at 3:52 pm', sub: 'film it. learn it.', body: () => `1. film everything. the first one is the real room
2. if its the same lie down
3. if anything changed go out the door
4. check the wardrobe. the window. the hall. listen. look at the phone too
5. 8 in a row
6. dont stop recording

things it got wrong so far (${g.found.length}/${g.total}):
${g.found.map(s => '- ' + s).join('\n') || '-'}` },
  { title: 'groceries', date: '9 April at 11:20 am', body: () => 'milk\nthe good bread\nbatteries\nask rowan if they want the desk\ncurtain hooks. blinds dont close all the way' },
  { title: 'dream again', date: '10 April at 4:06 am', body: () => 'same one. im in bed and the room is right except i know its not\n\nsomeone is standing at the end of the bed holding my phone up. filming me\n\nit has my shorts on' },
  { del: true, when: () => g.best >= 5, title: 'it isnt me', date: 'Deleted by this phone', body: () => `rowan if you get this it isnt me texting you

i did all 8. i filmed every corner for it. every time you get one right you are showing it what right looks like

it only has what the camera sees. thats why it wants it on. thats the only reason it wants you

so when its dark and it says ONE MORE
stop recording

then dont touch the phone. whatever you hear. it will ask. it will call. it can do my voice
dont touch it till you hear birds

e` },
];
export const DARK = [[3.5, 'rowan'], [7, 'i cant see'], [11.5, 'turn it on'], [15.5, 'please its cold'], [24, 'mum is here. she wants to see you'], [30, 'TURN IT ON']];
export const ENDS = {
  up: { n: 'ENDING 1 OF 2', t: 'It got up', p: ['Eight takes. Every corner, every hinge, the way your feet lie on the sheet.', 'At 4:00 someone carried your phone out of the room and answered your mother.'], hint: 'There is another way out. Eli deleted it.' },
  dark: { n: 'ENDING 2 OF 2', t: 'Stop recording', p: ['It only ever had what the camera could see.', 'They found him in the yard under the window. Cold, and breathing.'], hint: '' },
};
