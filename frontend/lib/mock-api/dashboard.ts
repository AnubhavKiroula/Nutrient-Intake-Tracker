// ============================================================
// NutriTrack AI — Mock API: Dashboard
// ============================================================

import { simulateDelay, calculatePercentage, toISODate } from '@/lib/utils'
import { MOCK_DELAY_MS } from '@/lib/constants'
import type { ApiResponse, DailySummary, WaterEntry, WaterSummary } from '@/types'
import { getStoredMeals } from './meals'
import { MOCK_NUTRITION_GOALS, MOCK_USER } from './fixtures/users'

// In-memory water log, seeded with a few entries for today.
const seedDate = toISODate()
const waterEntries: WaterEntry[] = [
  { time: '08:00', amount_ml: 500 },
  { time: '10:30', amount_ml: 400 },
  { time: '13:00', amount_ml: 600 },
  { time: '16:00', amount_ml: 300 },
].map(({ time, amount_ml }, index) => ({
  id: `w-${index + 1}`,
  user_id: MOCK_USER.id,
  date: seedDate,
  amount_ml,
  logged_at: `${seedDate}T${time}:00Z`,
}))

function getWaterEntries(date: string): WaterEntry[] {
  return waterEntries.filter((entry) => entry.date === date)
}

function sumWater(entries: WaterEntry[]): number {
  return entries.reduce((total, entry) => total + entry.amount_ml, 0)
}

export async function mockGetDailySummary(date: string): Promise<ApiResponse<DailySummary>> {
  await simulateDelay(MOCK_DELAY_MS.normal)

  // Read the live meal store, so edits and deletions show up here too
  const meals = getStoredMeals(date)

  const totals = meals.reduce(
    (acc, meal) => ({
      calories: acc.calories + meal.nutrition.calories,
      protein_g: acc.protein_g + meal.nutrition.protein_g,
      carbs_g: acc.carbs_g + meal.nutrition.carbs_g,
      fat_g: acc.fat_g + meal.nutrition.fat_g,
      fiber_g: acc.fiber_g + meal.nutrition.fiber_g,
      sugar_g: acc.sugar_g + meal.nutrition.sugar_g,
      sodium_mg: acc.sodium_mg + meal.nutrition.sodium_mg,
    }),
    { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0, fiber_g: 0, sugar_g: 0, sodium_mg: 0 }
  )

  return {
    success: true,
    data: {
      date,
      user_id: MOCK_USER.id,
      meals,
      totals,
      goals: MOCK_NUTRITION_GOALS,
      completion_percentage: calculatePercentage(totals.calories, MOCK_NUTRITION_GOALS.calories),
      water_intake_ml: sumWater(getWaterEntries(date)),
    },
    error: null,
  }
}

export async function mockGetWaterSummary(date: string): Promise<ApiResponse<WaterSummary>> {
  await simulateDelay(MOCK_DELAY_MS.fast)

  const entries = getWaterEntries(date)
  const totalMl = sumWater(entries)

  return {
    success: true,
    data: {
      date,
      total_ml: totalMl,
      goal_ml: MOCK_NUTRITION_GOALS.water_ml,
      entries,
      percentage: calculatePercentage(totalMl, MOCK_NUTRITION_GOALS.water_ml),
    },
    error: null,
  }
}

export async function mockAddWater(
  date: string,
  amount_ml: number
): Promise<ApiResponse<{ added: boolean; total_ml: number }>> {
  await simulateDelay(MOCK_DELAY_MS.fast)

  waterEntries.push({
    id: `w-mock-${Date.now()}`,
    user_id: MOCK_USER.id,
    date,
    amount_ml,
    logged_at: new Date().toISOString(),
  })

  return {
    success: true,
    data: { added: true, total_ml: sumWater(getWaterEntries(date)) },
    error: null,
  }
}
