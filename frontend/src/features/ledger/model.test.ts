import {expect,it} from 'vitest'
import {inr,validMoney,displayDate} from './model'
it('preserves paise and Indian grouping at the NUMERIC limit',()=>{
 expect(inr('-99999999999999.99')).toBe('-₹9,99,99,99,99,99,999.99')
 expect(displayDate('2025-12-01')).toBe('01/12/2025')
})
it.each(['0','0.00','-1','1.001','1e3','100000000000000',''])('rejects %s',value=>expect(validMoney(value)).toBe(false))
it('allows signed openings and positive transactions',()=>{
 expect(validMoney('-1',true)).toBe(true)
 expect(validMoney('0.01')).toBe(true)
})
