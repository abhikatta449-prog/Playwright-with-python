import base64
import pytest

from Pages.Login.login_page import LoginPage
from Utilities.read_config import AppConfiguration
from playwright.sync_api import sync_playwright
from Pages.Products.products_list_page import ProductsListPage


# -------------------------
# Browser Factory
# -------------------------
def get_browser(browser_name, playwright, launch_options):
    match browser_name:
        case "chromium":
            return playwright.chromium.launch(**launch_options)
        case "firefox":
            return playwright.firefox.launch(**launch_options)
        case "msedge":
            return playwright.chromium.launch(channel="msedge", **launch_options)
        case "webkit":
            return playwright.webkit.launch(**launch_options)
        case _:
            raise ValueError(f"Unsupported browser: {browser_name}")


# -------------------------
# Main Setup Fixture
# -------------------------
@pytest.fixture()
def setup(request, setup_browser):
    configuration = AppConfiguration.get_app_configuration()
    common_info = AppConfiguration.get_common_info()

    base_url = common_info["Url"]

    headless = configuration.get("Headless", "False").lower() == "true"
    slow_mo = float(configuration.get("SlowMo", 0))

    launch_options = {
        "headless": headless,
        "slow_mo": slow_mo
    }

    playwright = sync_playwright().start()
    browser = get_browser(setup_browser, playwright, launch_options)

    context_options = {"base_url": base_url}

    if setup_browser in ["firefox", "webkit"]:
        browser_context = browser.new_context(
            **context_options,
            viewport={"width": 1920, "height": 1080}
        )
    else:
        browser_context = browser.new_context(
            **context_options,
            no_viewport=True
        )

    browser_context.set_default_navigation_timeout(
        float(configuration.get("DefaultNavigationTimeout", 30000))
    )
    browser_context.set_default_timeout(
        float(configuration.get("DefaultTimeout", 30000))
    )

    page = browser_context.new_page()

    request.cls.page = page

    page.goto(base_url)

    yield page

    page.close()
    browser.close()
    playwright.stop()


# -------------------------
# Screenshot on Failure Hook
# -------------------------
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item):
    outcome = yield
    report = outcome.get_result()

    pytest_html = item.config.pluginmanager.getplugin("html")

    if report.when in ("call", "setup") and report.failed:
        if "setup" in item.fixturenames:
            page = item.funcargs.get("setup")

            if page:
                screenshot = page.screenshot()
                encoded = base64.b64encode(screenshot).decode()

                extra = getattr(report, "extra", [])
                extra.append(pytest_html.extras.image(encoded, "Failure Screenshot"))
                report.extras = extra


# -------------------------
# Login Fixture
# -------------------------
@pytest.fixture()
def login(request) -> ProductsListPage:
    config = AppConfiguration.get_common_info()

    username = config["ValidUserName"]
    password = config["ValidPassword"]

    login_page = LoginPage(request.cls.page)
    login_page.login_to_application(username, password)

    return ProductsListPage(request.cls.page)


# -------------------------
# CLI option for browser
# -------------------------
def pytest_addoption(parser):
    parser.addoption(
        "--browser-name",
        action="store",
        default="chromium",
        help="chromium, firefox, webkit, msedge"
    )


@pytest.fixture()
def setup_browser(request):
    return request.config.getoption("--browser-name")