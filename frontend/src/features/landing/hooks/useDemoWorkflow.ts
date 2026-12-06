import { useReducer } from 'react'
import { demoScenarios, type DemoScenario } from '../data/demoScenarios'

export const demoStages = ['ready', 'classification', 'knowledge', 'draft', 'review', 'published'] as const

type State = {
  scenario: DemoScenario
  stage: typeof demoStages[number]
  draft: string
  manual: boolean
}
type Action =
  | { type: 'scenario'; scenario: DemoScenario }
  | { type: 'edit'; text: string }
  | { type: 'reset' | 'analyze' | 'retrieve' | 'generate' | 'reject' | 'approve' | 'revise' | 'publish' }

function initial(scenario: DemoScenario): State {
  return { scenario, stage: 'ready', draft: '', manual: false }
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'scenario': return initial(action.scenario)
    case 'reset': return initial(state.scenario)
    case 'analyze': return state.stage === 'ready' ? { ...state, stage: 'classification' } : state
    case 'retrieve': return state.stage === 'classification' ? { ...state, stage: 'knowledge' } : state
    case 'generate':
      return state.stage === 'knowledge'
        ? { ...state, stage: 'draft', draft: demoScenarios[state.scenario].draft }
        : state
    case 'edit': return state.stage === 'draft' ? { ...state, draft: action.text } : state
    case 'reject': return state.stage === 'draft' ? { ...state, draft: '', manual: true } : state
    case 'approve': return state.stage === 'draft' && state.draft.trim() ? { ...state, stage: 'review' } : state
    case 'revise': return state.stage === 'review' ? { ...state, stage: 'draft' } : state
    case 'publish': return state.stage === 'review' ? { ...state, stage: 'published' } : state
  }
}

export function useDemoWorkflow() {
  return useReducer(reducer, 'refund', initial)
}
