import { createContext, useContext } from 'react'

export const TemaContext = createContext()

export function useTema() {
    return useContext(TemaContext)
}
