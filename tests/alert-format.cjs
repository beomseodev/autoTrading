const {test} = require('node:test');
const assert = require('node:assert/strict');
const {describeRule, describeValues,describeState} = require('../app/static/alert-format.js');
test('200 day band shows the last side even when the latest close is inside',()=>{
  const values={close:100.25,sma:100,gapPct:0.25};
  const rule={kind:'ma200_band',enabled:true,metadata:{currency:'USD'},last_result:{side:'down',values}};
  assert.match(describeRule(rule.kind,{}),/±1%.*반대/);
  assert.match(describeState(rule),/하단.*100.25 USD.*100 USD.*\+0.2500%/);
  assert.equal(describeState({...rule,enabled:false}),'');
});
test('conditions explain selected parameters and events without exposing JSON', () => {
  assert.match(describeRule('price_ma_cross', {period:200, average:'sma', direction:'up'}), /200거래일.*상향/);
  assert.match(describeRule('daily_change', {thresholdPct:5, direction:'both'}), /5%/);
  assert.match(describeValues({previousValue:99,value:101,threshold:100}), /전일 값: 99.*당일 값: 101.*기준: 100/);
  assert.equal(describeValues({}), '비교 수치 없음');
});
test('daily change and ranges never display an internal zero as their actual threshold',()=>{
  const text=describeValues({value:6,threshold:0,close:106},'daily_change',{thresholdPct:5,direction:'up'},'USD');
  assert.match(text,/6%/);assert.match(text,/5%/);assert.doesNotMatch(text,/기준: 0/);
  assert.doesNotMatch(describeValues({value:106,threshold:0,previousHigh:100,previousLow:90},'range_breakout',{},'USD'),/기준: 0/);
});
test('retest current state is separate from a historical waiting result',()=>{
  const rule={kind:'retest',enabled:true,evaluation_state:{date:'2026-10-22',level:100},metadata:{currency:'USD'}};
  assert.match(describeState(rule),/2026-10-22.*100 USD.*대기 중/);
  assert.match(describeState({...rule,enabled:false}),/대기 없음/);
});
test('relative performance explains subtraction and uses percentage points',()=>{
  assert.match(describeRule('relative_performance',{period:20,benchmark:'SPY',thresholdPct:0,direction:'up'}),/SPY.*뺀 차이.*0%p.*현금배당 제외/);
  assert.match(describeValues({value:-2,threshold:0},'relative_performance',{},'USD'),/-2%p.*0%p/);
});
