// ============================================================
// NutriTrack AI — Mock API: Meals
// ============================================================

import { simulateDelay } from '@/lib/utils'
import { MOCK_DELAY_MS } from '@/lib/constants'
import type { ApiResponse, LogMealInput, MealEntry, NutritionInfo } from '@/types'
import { MOCK_FOODS } from './fixtures/foods'
import { MOCK_MEALS } from './fixtures/meals'
import { MOCK_USER } from './fixtures/users'

/**
 * Nutrition for `servings` servings of a food, given its per-serving values.
 * A meal's `quantity` is a serving count (1.5 = one and a half servings),
 * not a weight, so it multiplies the per-serving values directly.
 */
function scaleNutrition(perServing: NutritionInfo, servings: number): NutritionInfo {
  const toTenth = (value: number) => Math.round(value * servings * 10) / 10
  return {
    calories: Math.round(perServing.calories * servings),
    protein_g: toTenth(perServing.protein_g),
    carbs_g: toTenth(perServing.carbs_g),
    fat_g: toTenth(perServing.fat_g),
    fiber_g: toTenth(perServing.fiber_g),
    sugar_g: toTenth(perServing.sugar_g),
    sodium_mg: Math.round(perServing.sodium_mg * servings),
  }
}

// Keep an in-memory store that persists across queries in the same session
let localMeals: MealEntry[] = [...MOCK_MEALS]

/** Current contents of the mock meal store for one day (shared with the daily summary). */
export function getStoredMeals(date: string): MealEntry[] {
  return localMeals.filter((meal) => meal.date === date)
}

export async function mockGetMeals(date: string): Promise<ApiResponse<MealEntry[]>> {
  await simulateDelay(MOCK_DELAY_MS.normal)
  return { success: true, data: getStoredMeals(date), error: null }
}

export async function mockAddMeal(input: LogMealInput): Promise<ApiResponse<MealEntry>> {
  await simulateDelay(MOCK_DELAY_MS.normal)

  const food = MOCK_FOODS.find((f) => f.id === input.food_id)
  if (!food) {
    return { success: false, data: null, error: { code: 'NOT_FOUND', message: 'Food not found' } }
  }
  if (!(input.quantity > 0)) {
    return {
      success: false,
      data: null,
      error: { code: 'VALIDATION_ERROR', message: 'Quantity must be greater than zero' },
    }
  }

  const now = new Date().toISOString()
  const newMeal: MealEntry = {
    ...input,
    id: `meal-mock-${Date.now()}`,
    user_id: MOCK_USER.id,
    food,
    serving_unit: food.serving_unit,
    nutrition: scaleNutrition(food.nutrition, input.quantity),
    created_at: now,
    updated_at: now,
  }
  localMeals.push(newMeal)
  return { success: true, data: newMeal, error: null }
}

export async function mockUpdateMeal(
  id: string,
  quantity: number,
  notes?: string
): Promise<ApiResponse<MealEntry>> {
  await simulateDelay(MOCK_DELAY_MS.normal)
  const index = localMeals.findIndex((m) => m.id === id)
  if (index === -1) {
    return {
      success: false,
      data: null,
      error: { code: 'NOT_FOUND', message: 'Meal entry not found' },
    }
  }

  const existing = localMeals[index]!

  const updated: MealEntry = {
    ...existing,
    quantity,
    notes,
    nutrition: scaleNutrition(existing.food.nutrition, quantity),
    updated_at: new Date().toISOString(),
  }

  localMeals[index] = updated
  return { success: true, data: updated, error: null }
}

export async function mockDeleteMeal(id: string): Promise<ApiResponse<{ deleted: boolean }>> {
  await simulateDelay(MOCK_DELAY_MS.normal)
  localMeals = localMeals.filter((m) => m.id !== id)
  return { success: true, data: { deleted: true }, error: null }
}
