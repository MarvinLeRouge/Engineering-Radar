import pytest
from radar_audit.runners.route_auth_common import is_access_name
from radar_audit.runners.route_auth_runner import RouteAuthRunner


def _write(root, files):
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def _statuses(root, files, exclude=()):
    _write(root, files)
    output = RouteAuthRunner().run(root, [root / e for e in exclude])
    assert output.exit_code == 0
    return {f"{r['method']} {r['path']}": r["status"] for r in output.raw_output["routes"]}


@pytest.mark.parametrize(
    "name",
    [
        "get_current_user",
        "require_admin",
        "require_token",
        "require_api_key",
        "JwtAuthGuard",
        "RolesGuard",
        "authenticate",
        "requireOwner",
        "auth:sanctum",
        "oauth2_scheme",
    ],
)
def test_access_names(name):
    assert is_access_name(name)


@pytest.mark.parametrize(
    "name",
    [
        "get_db_session",
        "users_coll",
        "get_user_repository",
        "AppThrottlerGuard",
        "throttle:login",
        "get_settings",
        "get_token_service",
    ],
)
def test_names_that_are_not_access_control(name):
    assert not is_access_name(name)


def test_no_route_gives_an_empty_list(tmp_path):
    assert _statuses(tmp_path, {"main.py": "print('hello')\n"}) == {}


def test_fastapi_route_level_protection(tmp_path):
    source = """
from fastapi import Depends, FastAPI, Security
app = FastAPI()

@app.get("/items")
def items(session=Depends(get_db_session)): ...

@app.post("/items", dependencies=[Depends(require_api_key)])
def create(): ...

@app.put("/items")
def replace(user: Annotated[User, Depends(get_current_user)]): ...

@app.patch("/items")
def update(caller=Security(scheme)): ...

@app.delete("/items")
def remove(_=Depends(deps.require_role("admin"))): ...

@app.websocket("/ws")
async def ws(websocket: WebSocket): ...

@mock.patch("module.attr")
def not_a_route(): ...
"""
    assert _statuses(tmp_path, {"main.py": source}) == {
        "GET /items": "unprotected",
        "POST /items": "protected",
        "PUT /items": "protected",
        "PATCH /items": "protected",
        "DELETE /items": "protected",
        "WEBSOCKET /ws": "unprotected",
    }


def test_fastapi_alias_and_transitive_dependency(tmp_path):
    files = {
        "app/deps.py": (
            "CurrentUser = Annotated[User, Depends(get_current_user)]\n"
            "def owned_cache(cache_id: str, user: CurrentUser): ...\n"
        ),
        "app/routes.py": (
            "router = APIRouter(prefix='/caches')\n"
            "@router.get('/mine')\n"
            "def mine(user: CurrentUser): ...\n"
            "@router.delete('/{cache_id}')\n"
            "def remove(cache=Depends(owned_cache)): ...\n"
        ),
    }
    assert _statuses(tmp_path, files) == {
        "GET /caches/mine": "protected",
        "DELETE /caches/{cache_id}": "protected",
    }


def test_fastapi_shared_router_carries_its_protection(tmp_path):
    files = {
        "app/maintenance/_router.py": (
            "router = APIRouter(prefix='/maintenance', dependencies=[Depends(require_admin)])\n"
        ),
        "app/maintenance/cleanup.py": (
            "from ._router import router\n"
            "@router.delete('/db_cleanup')\ndef cleanup(key: str): ...\n"
        ),
    }
    assert _statuses(tmp_path, files) == {"DELETE /maintenance/db_cleanup": "protected"}


def test_fastapi_protection_and_prefix_given_by_include_router(tmp_path):
    files = {
        "src/app/main.py": (
            "from app.routers import findings\n"
            "from app.routers.quests import router as quests_router\n"
            "app = FastAPI()\n"
            "api = APIRouter(prefix='/api', dependencies=[Depends(require_token)])\n"
            "api.include_router(findings.router)\n"
            "app.include_router(api)\n"
            "app.include_router(quests_router, prefix='/open')\n"
        ),
        "src/app/routers/findings.py": (
            "router = APIRouter()\n@router.post('/findings')\ndef create(): ...\n"
        ),
        "src/app/routers/quests.py": (
            "router = APIRouter()\n@router.get('/')\ndef quests(): ...\n"
        ),
    }
    assert _statuses(tmp_path, files) == {
        "POST /api/findings": "protected",
        "GET /open/": "unprotected",
    }


def test_fastapi_authentication_middleware_protects_the_app(tmp_path):
    source = (
        "app = FastAPI()\napp.add_middleware(AuthenticationMiddleware)\n"
        "@app.post('/items')\ndef create(): ...\n"
    )
    assert _statuses(tmp_path, {"main.py": source}) == {"POST /items": "protected"}


def test_public_routes(tmp_path):
    source = """
app = FastAPI()
@app.get("/")
def home(): ...
@app.get("/app.js")
def script(): ...
@app.get("/healthz")
def health(): ...
@app.post("/auth/login")
def login(): ...
@app.post("/auth/refresh")
def refresh(): ...
@app.post("/caches/refresh")
def refresh_caches(): ...
@app.delete("/health")
def odd(): ...
"""
    assert _statuses(tmp_path, {"main.py": source}) == {
        "GET /": "public",
        "GET /app.js": "public",
        "GET /healthz": "public",
        "POST /auth/login": "public",
        "POST /auth/refresh": "public",
        "POST /caches/refresh": "unprotected",
        "DELETE /health": "unprotected",
    }


_NEST_PACKAGE = '{"dependencies": {"@nestjs/core": "11"}}'
_NEST_CONTROLLER = """
import { Controller, Get } from '@nestjs/common';
/** @Get('ghost') in a comment */
@Controller('notes')
export class NotesController {
  @Get(':id')
  one(@Param('id') id: string) {}

  @Public()
  @Throttle({ default: { limit: 5 } })
  @Post('contact')
  contact(@Body() dto: Dto) {}

  @UseGuards(AuthGuard('jwt'))
  @Delete(':id')
  remove() {}
}

@UseGuards(JwtAuthGuard)
@Controller('admin')
export class AdminController {
  @Patch()
  update() {}
}
"""


def test_nest_guards(tmp_path):
    files = {"package.json": _NEST_PACKAGE, "src/notes.controller.ts": _NEST_CONTROLLER}
    assert _statuses(tmp_path, files) == {
        "GET /notes/:id": "unprotected",
        "POST /notes/contact": "public",
        "DELETE /notes/:id": "protected",
        "PATCH /admin": "protected",
    }


@pytest.mark.parametrize(
    ("guard", "expected"), [("JwtAuthGuard", "protected"), ("AppThrottlerGuard", "unprotected")]
)
def test_nest_global_guard(tmp_path, guard, expected):
    files = {
        "package.json": _NEST_PACKAGE,
        "src/app.module.ts": f"providers: [{{ provide: APP_GUARD, useClass: {guard} }}]",
        "src/notes.controller.ts": _NEST_CONTROLLER,
    }
    statuses = _statuses(tmp_path, files)
    assert statuses["GET /notes/:id"] == expected
    assert statuses["POST /notes/contact"] == "public"


_FASTIFY_PACKAGE = '{"dependencies": {"fastify": "5"}}'


def test_fastify_hooks_and_registered_prefix(tmp_path):
    files = {
        "package.json": _FASTIFY_PACKAGE,
        "src/app.ts": "await app.register(puzzleRoutes, { prefix: '/puzzles' });\n",
        "src/puzzles.ts": """
export async function puzzleRoutes(app) {
  // typed.get('/commented', {})
  typed.get('/', { handler: async (request, reply) => reply.send(request.user) });
  typed.post('/', { preHandler: [authenticate, requireMember], handler: create });
  typed.put<{ Body: B }>('/:id', { preHandler: rateLimit, handler: replace });
  app.route({ method: 'DELETE', url: '/:id', onRequest: app.authenticate, handler: remove });
  await axios.get('/elsewhere');
}
""",
    }
    assert _statuses(tmp_path, files) == {
        "GET /puzzles/": "unprotected",
        "POST /puzzles/": "protected",
        "PUT /puzzles/:id": "unprotected",
        "DELETE /puzzles/:id": "protected",
    }


def test_fastify_file_level_hook_protects_every_route(tmp_path):
    files = {
        "package.json": _FASTIFY_PACKAGE,
        "src/notes.js": (
            "app.addHook('onRequest', async (request) => { await request.jwtVerify(); });\n"
            "app.post('/notes', create);\n"
        ),
    }
    assert _statuses(tmp_path, files) == {"POST /notes": "protected"}


def test_express_positional_middleware(tmp_path):
    files = {
        "package.json": '{"dependencies": {"express": "5"}}',
        "src/notes.js": (
            "router.post('/notes', requireAuth, create);\n"
            "router.delete('/notes', removeUserToken);\n"
        ),
    }
    assert _statuses(tmp_path, files) == {
        "POST /notes": "protected",
        "DELETE /notes": "unprotected",
    }


def test_frontend_http_client_declares_no_route(tmp_path):
    files = {
        "package.json": '{"dependencies": {"vue": "3"}}',
        "src/client.ts": "api.get('/users', {})\n",
    }
    assert _statuses(tmp_path, files) == {}


def test_laravel_groups_and_middleware(tmp_path):
    source = """<?php
// Route::get('commented', X::class); it's a comment
Route::post('login', [LoginController::class, 'login'])->middleware('throttle:login');
Route::bind('activity', function (string $id) { return Activity::find($id); });
Route::middleware('auth:sanctum')->prefix('v1')->group(function () {
    Route::post('logout-all', [LoginController::class, 'all']);
    Route::prefix('admin')->group(function () {
        Route::apiResource('activities', ActivityController::class);
    });
});
Route::group(['middleware' => ['auth']], function () {
    Route::get('stats', [StatsController::class, 'index']);
});
Route::post('{tunnel}', Tunnel::class)->middleware('throttle:tunnel');
Route::get('open', fn () => 'x');
Route::delete('items/{id}', Remove::class)->middleware(['can:delete,item']);
"""
    web = "<?php\nRoute::get('/{any}', function () { return view('app'); })->where('any', '.*');\n"
    assert _statuses(tmp_path, {"routes/api.php": source, "routes/web.php": web}) == {
        "POST /login": "public",
        "POST /v1/logout-all": "protected",
        "RESOURCE /v1/admin/activities": "protected",
        "GET /stats": "protected",
        "POST /{tunnel}": "unprotected",
        "GET /open": "unprotected",
        "DELETE /items/{id}": "protected",
        "GET /{any}": "public",
    }


def test_tests_and_excluded_paths_are_left_out_and_lines_are_reported(tmp_path):
    source = "app = FastAPI()\n\n@app.get('/items')\ndef items(): ...\n"
    files = {"app/main.py": source, "tests/fake.py": source, "gen/main.py": source}
    _write(tmp_path, files)
    routes = RouteAuthRunner().run(tmp_path, [tmp_path / "gen"]).raw_output["routes"]
    assert [(r["file"], r["line"], r["framework"]) for r in routes] == [
        ("app/main.py", 3, "fastapi")
    ]


def test_unparsable_python_file_is_ignored(tmp_path):
    assert _statuses(tmp_path, {"broken.py": "def (:\n"}) == {}


def test_fastapi_check_made_in_the_handler_body(tmp_path):
    source = """
app = FastAPI()
@app.post("/confirm")
def confirm(body: TokenBody):
    user = consume_token(body.token)
@app.post("/registrations")
def sign_up(body: Body):
    check_ip_limit(body)
    send(issue_token(body.email))
"""
    assert _statuses(tmp_path, {"main.py": source}) == {
        "POST /confirm": "protected",
        "POST /registrations": "unprotected",
    }


def test_laravel_route_declared_after_its_attributes(tmp_path):
    source = """<?php
Route::middleware(['auth'])->get('profile', Show::class);
Route::prefix('v1')->post('items', Store::class)->name('items');
"""
    assert _statuses(tmp_path, {"routes/api.php": source}) == {
        "GET /profile": "protected",
        "POST /v1/items": "unprotected",
    }


def test_malformed_sources_do_not_stop_the_scan(tmp_path):
    files = {
        "a.py": "from b import router\n@router.get('/loop')\ndef f(): ...\n",
        "b.py": "from a import router\nfrom .....far import router as other\n",
        "package.json": _FASTIFY_PACKAGE,
        "c.js": "app.get(); app.use(); app.addHook(); app.register(); app.route(); app.get('/a', ",
        "routes/d.php": "<?php Route::get(); Route::group(function () { Route::post('open', ",
    }
    assert _statuses(tmp_path, files)["GET /loop"] == "unprotected"
