const money = new Intl.NumberFormat('es-PA', { style: 'currency', currency: 'USD' })
const dateTime = new Intl.DateTimeFormat('es-PA', { dateStyle: 'medium', timeStyle: 'short' })

export const formatMoney = (amount: string | number): string => money.format(Number(amount))
export const formatDateTime = (iso: string): string => dateTime.format(new Date(iso))
