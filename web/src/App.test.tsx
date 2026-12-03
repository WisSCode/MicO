import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter } from 'react-router'
import { ordersList } from './api/generated/orders/orders'
import { createQueryClient } from './api/queryClient'
import App from './App'
import { routes } from './routes/routes'
import { useSessionStore } from './session/store'
import { fakeApi, json, makeUser, problem } from './test/api'

function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(<App queryClient={createQueryClient()} router={router} />)
  return router
}

const emptyPage = () => json({ count: 0, next: null, previous: null, results: [] })
const noSession = () => problem(401, 'no_session', 'No hay una sesión activa.')
// Generada en cada ejecución: no se versionan contraseñas
const password = `Prueba-${crypto.randomUUID()}`

beforeEach(() => {
  useSessionStore.setState({ status: 'loading', accessToken: null, user: null })
})

describe('sesión y navegación', () => {
  it('sin sesión, la raíz lleva al login', async () => {
    fakeApi({ 'POST auth/refresh/': noSession })
    const router = open('/')

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
  })

  it('tras iniciar sesión vuelve a la página que se quería abrir', async () => {
    fakeApi({
      'POST auth/refresh/': noSession,
      'POST auth/login/': () => json({ access: 'a1', user: makeUser('customer') }),
      'GET orders/': emptyPage,
    })
    const router = open('/cliente/pedidos')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Correo'), 'cliente@mico.test')
    await user.type(screen.getByLabelText('Contraseña'), password)
    await user.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('heading', { name: 'Pedidos' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/cliente/pedidos')
  })

  it('muestra el motivo cuando el login falla', async () => {
    fakeApi({
      'POST auth/refresh/': noSession,
      'POST auth/login/': () =>
        problem(401, 'invalid_credentials', 'Correo o contraseña incorrectos.'),
    })
    open('/login')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Correo'), 'x@mico.test')
    await user.type(screen.getByLabelText('Contraseña'), password)
    await user.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('incorrectos')
  })

  it('recupera la sesión y no deja entrar a la sección de otro rol', async () => {
    fakeApi({
      'POST auth/refresh/': () => json({ access: 'a1' }),
      'GET auth/me/': () => json(makeUser('merchant')),
      'GET merchant/stores/': emptyPage,
      'GET orders/': emptyPage,
    })
    const router = open('/cliente')

    expect(await screen.findByRole('heading', { name: 'Mis comercios' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/comercio')
  })

  it('cerrar sesión lleva al login', async () => {
    const calls = fakeApi({
      'POST auth/refresh/': () => json({ access: 'a1' }),
      'GET auth/me/': () => json(makeUser('customer')),
      'POST auth/logout/': () => new Response(null, { status: 204 }),
    })
    open('/cliente/perfil')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(calls('POST auth/logout/')).toBe(1)
  })
})

describe('portada del cliente', () => {
  it('lista comercios y busca por nombre', async () => {
    const merchant = {
      id: 1,
      name: 'Pizzería Prueba',
      accepting_orders: true,
      delivery_fee: '1.50',
    }
    fakeApi({
      'POST auth/refresh/': () => json({ access: 'a1' }),
      'GET auth/me/': () => json(makeUser('customer')),
      'GET merchants/': () => json({ count: 1, next: null, previous: null, results: [merchant] }),
      'GET products/': emptyPage,
      'GET addresses/': emptyPage,
      'GET orders/': emptyPage,
      'GET cart/': () => json({ items: [], subtotal: '0.00' }),
    })
    const router = open('/cliente')
    const user = userEvent.setup()

    expect(
      await screen.findByRole('heading', { level: 3, name: 'Pizzería Prueba' }),
    ).toBeInTheDocument()
    await user.type(screen.getByLabelText('Buscar comercios'), 'pizza')
    await user.click(screen.getByRole('button', { name: 'Buscar' }))

    await waitFor(() => {
      expect(router.state.location.search).toBe('?buscar=pizza')
    })
  })
})

describe('compra del cliente', () => {
  it('agrega un plato desde el menú y muestra el carrito', async () => {
    const dish = { id: 7, merchant: 1, name: 'Margarita', price: '8.50', option_groups: [] }
    const store = { id: 1, name: 'Pizzería Prueba', accepting_orders: true, hours: [] }
    let added = false
    const calls = fakeApi({
      'POST auth/refresh/': () => json({ access: 'a1' }),
      'GET auth/me/': () => json(makeUser('customer')),
      'GET merchants/pizzeria/': () => json(store),
      'GET merchants/pizzeria/products/': () =>
        json({ count: 1, next: null, previous: null, results: [dish] }),
      'GET cart/': () => json({ subtotal: '8.50', items: added ? [{ id: 1, quantity: 1 }] : [] }),
      'POST cart/items/': () => {
        added = true
        return json({ subtotal: '8.50', items: [] }, 201)
      },
    })
    open('/cliente/comercios/pizzeria')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: /Margarita/ }))
    await user.click(screen.getByRole('button', { name: /^Agregar/ }))

    expect(await screen.findByRole('link', { name: 'Ver carrito (1)' })).toBeInTheDocument()
    expect(calls('POST cart/items/')).toBe(1)
  })
})

describe('paneles de operación', () => {
  const order = {
    id: 9,
    status: 'pending',
    allowed_actions: ['accept'],
    items: [],
    total: '9.50',
    merchant_name: 'Pizzería Prueba',
    customer_name: 'Ana',
    created_at: '2026-01-01T12:00:00Z',
    courier: null,
  }
  const page = (results: unknown[]) => json({ count: 1, next: null, previous: null, results })

  it('el comercio acepta un pedido nuevo', async () => {
    const calls = fakeApi({
      'POST auth/refresh/': () => json({ access: 'a1' }),
      'GET auth/me/': () => json(makeUser('merchant')),
      'GET merchant/stores/': emptyPage,
      'GET orders/': () => page([order]),
      'POST orders/9/accept/': () => json(order),
    })
    open('/comercio')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Aceptar pedido 9' }))

    expect(calls('POST orders/9/accept/')).toBe(1)
  })

  it('el repartidor disponible toma un pedido', async () => {
    const offer = {
      id: 9,
      merchant_name: 'Pizzería Prueba',
      distance_m: 1200,
      delivery_fee: '1.50',
    }
    const calls = fakeApi({
      'POST auth/refresh/': () => json({ access: 'a1' }),
      'GET auth/me/': () => json(makeUser('courier')),
      'GET courier/profile/': () =>
        json({ approval_status: 'approved', availability: 'available' }),
      'GET orders/': emptyPage,
      'GET courier/available-orders/': () => page([offer]),
      'POST courier/orders/9/claim/': () => json(order),
    })
    open('/repartidor')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Tomar pedido' }))

    expect(calls('POST courier/orders/9/claim/')).toBe(1)
    // jsdom no tiene geolocalización
    expect(screen.getByRole('button', { name: 'Reintentar ubicación' })).toBeInTheDocument()
  })
})

describe('renovación del access token', () => {
  it('varias peticiones vencidas comparten una sola renovación', async () => {
    useSessionStore.getState().signIn('vencido', makeUser('customer'))
    const calls = fakeApi({
      'GET orders/': ({ headers }) =>
        headers.get('Authorization') === 'Bearer nuevo'
          ? emptyPage()
          : problem(401, 'token_not_valid', 'Token vencido.'),
      'POST auth/refresh/': () => json({ access: 'nuevo' }),
    })

    await Promise.all([ordersList(), ordersList(), ordersList()])

    expect(calls('POST auth/refresh/')).toBe(1)
    expect(useSessionStore.getState().accessToken).toBe('nuevo')
  })

  it('cierra la sesión local si ya no se puede renovar', async () => {
    useSessionStore.getState().signIn('vencido', makeUser('customer'))
    fakeApi({
      'GET orders/': () => problem(401, 'token_not_valid', 'Token vencido.'),
      'POST auth/refresh/': noSession,
    })

    await expect(ordersList()).rejects.toMatchObject({ status: 401 })

    expect(useSessionStore.getState().status).toBe('anonymous')
  })

  it('no sigue actuando si la cookie ahora es de otra cuenta', async () => {
    useSessionStore.getState().signIn('vencido', makeUser('customer'))
    const otherAccount = `x.${btoa(JSON.stringify({ user_id: '999' }))}.x`
    const calls = fakeApi({
      'GET orders/': () => problem(401, 'token_not_valid', 'Token vencido.'),
      'POST auth/refresh/': () => json({ access: otherAccount }),
    })

    await expect(ordersList()).rejects.toMatchObject({ status: 401 })

    expect(calls('GET orders/')).toBe(1)
    expect(useSessionStore.getState().status).toBe('anonymous')
  })
})

describe('registro y verificación', () => {
  it('valida antes de enviar y muestra los errores del servidor', async () => {
    const calls = fakeApi({
      'POST auth/refresh/': noSession,
      'POST auth/register/': () =>
        problem(400, 'invalid', 'Datos inválidos.', { password: ['Contraseña muy común.'] }),
    })
    open('/registro')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Crear cuenta' }))
    expect(await screen.findByText('Escribe tu nombre.')).toBeInTheDocument()
    expect(calls('POST auth/register/')).toBe(0)

    await user.type(screen.getByLabelText('Nombre completo'), 'Ana Pérez')
    await user.type(screen.getByLabelText('Correo'), 'ana@mico.test')
    await user.type(screen.getByLabelText('Contraseña'), password)
    await user.click(screen.getByRole('button', { name: 'Crear cuenta' }))

    expect(await screen.findByText('Contraseña muy común.')).toBeInTheDocument()
  })

  it('confirma el correo y abre la sesión', async () => {
    fakeApi({
      'POST auth/refresh/': noSession,
      'POST auth/verify-email/': () => json({ access: 'a1', user: makeUser('courier') }),
      'GET courier/profile/': () =>
        json({ approval_status: 'pending', availability: 'offline', vehicle_type: 'car' }),
    })
    const router = open('/verificar-correo?uid=abc&token=def')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Contraseña'), password)
    await user.click(screen.getByRole('button', { name: 'Confirmar cuenta' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/repartidor')
    })
  })
})
