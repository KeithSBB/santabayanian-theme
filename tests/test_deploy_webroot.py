#!/usr/bin/env python3
"""Deploy must keep internal scripts and unit files out of the public webroot."""
from __future__ import annotations
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy-theme.sh"
SERVICE = ROOT / "deploy" / "theme-builder" / "theme-builder.service"
NEW_SCRIPT_DIR = "/opt/santabayanian-theme/scripts"


def run_deploy(dest: Path, app_dir: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["APP_DIR"] = str(app_dir)
    env["SCRIPT_DIR"] = str(app_dir / "scripts")
    env["DEPLOY_DIR"] = str(app_dir / "deploy")
    return subprocess.run(
        ["bash", str(DEPLOY), str(ROOT), str(dest)],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )


class DeployWebrootTests(unittest.TestCase):
    def test_deploy_installs_scripts_outside_webroot(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dest = tmp_path / "webroot"
            app_dir = tmp_path / "app"
            dest.mkdir()
            run_deploy(dest, app_dir)

            script_dir = app_dir / "scripts"
            self.assertTrue((script_dir / "build-theme.py").is_file())
            self.assertTrue((script_dir / "site_content.py").is_file())
            self.assertFalse((dest / "scripts").exists())
            self.assertFalse((dest / "deploy").exists())
            self.assertTrue((dest / "css" / "theme.css").is_file())
            self.assertTrue((dest / "robots.txt").is_file())
            self.assertTrue((app_dir / "deploy" / "theme-builder" / "theme-builder.service").is_file())

    def test_deploy_does_not_overwrite_generated_sitemap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dest = tmp_path / "webroot"
            app_dir = tmp_path / "app"
            dest.mkdir()
            generated = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                "  <url><loc>https://santabayanian.com/blog/started-new-project/</loc></url>\n"
                "</urlset>\n"
            )
            (dest / "sitemap.xml").write_text(generated, encoding="utf-8")
            run_deploy(dest, app_dir)
            self.assertEqual((dest / "sitemap.xml").read_text(encoding="utf-8"), generated)
            self.assertTrue((dest / "robots.txt").is_file())

    def test_deploy_removes_stale_webroot_scripts_and_deploy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dest = tmp_path / "webroot"
            app_dir = tmp_path / "app"
            stale_scripts = dest / "scripts"
            stale_deploy = dest / "deploy" / "theme-builder"
            stale_scripts.mkdir(parents=True)
            stale_deploy.mkdir(parents=True)
            (stale_scripts / "build-theme.py").write_text("stale script\n", encoding="utf-8")
            (stale_deploy / "theme-builder.env").write_text("STALE=1\n", encoding="utf-8")

            run_deploy(dest, app_dir)

            self.assertFalse((dest / "scripts").exists())
            self.assertFalse((dest / "deploy").exists())
            self.assertTrue((app_dir / "scripts" / "build-theme.py").is_file())
            self.assertNotEqual(
                (app_dir / "scripts" / "build-theme.py").read_text(encoding="utf-8"),
                "stale script\n",
            )

    def test_installed_scripts_run_from_non_webroot_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dest = tmp_path / "webroot"
            app_dir = tmp_path / "app"
            theme_dir = tmp_path / "theme"
            dest.mkdir()
            theme_dir.mkdir()
            (dest / "index.html").write_text("<html><body></body></html>\n", encoding="utf-8")
            run_deploy(dest, app_dir)

            env = os.environ.copy()
            env["BLOG_WEBROOT"] = str(dest)
            env["THEME_WEBROOT"] = str(dest)
            env["THEME_DIR"] = str(theme_dir)
            env["WEBSITE_DIR"] = str(tmp_path / "website")
            env["VIDEOS_DIR"] = str(tmp_path / "videos")
            env["BLOG_DIR"] = str(tmp_path / "blog")
            env["THEME_DEBOUNCE_SEC"] = "0"

            build = subprocess.run(
                ["python3", str(app_dir / "scripts" / "build-theme.py")],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(build.returncode, 0, build.stderr + build.stdout)
            self.assertTrue((dest / "images" / "site" / "theme.json").is_file())

            content = subprocess.run(
                ["python3", str(app_dir / "scripts" / "site_content.py")],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(content.returncode, 0, content.stderr + content.stdout)

    def test_deploy_refuses_script_dir_inside_webroot(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dest = tmp_path / "webroot"
            dest.mkdir()
            env = os.environ.copy()
            env["APP_DIR"] = str(dest)
            env["SCRIPT_DIR"] = str(dest / "scripts")
            env["DEPLOY_DIR"] = str(tmp_path / "app" / "deploy")
            result = subprocess.run(
                ["bash", str(DEPLOY), str(ROOT), str(dest)],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((dest / "scripts").exists())

    def test_theme_builder_service_uses_non_webroot_script_path(self):

        text = SERVICE.read_text(encoding="utf-8")
        self.assertIn("Type=oneshot", text)
        self.assertIn("User=nginx", text)
        self.assertIn("EnvironmentFile=-/etc/santabayanian/theme-builder.env", text)
        self.assertIn("ExecStart=/usr/bin/python3 %s/build-theme.py" % NEW_SCRIPT_DIR, text)
        self.assertIn("ExecStart=/usr/bin/python3 %s/site_content.py" % NEW_SCRIPT_DIR, text)
        self.assertNotIn("/var/www/santabayanian/scripts", text)


if __name__ == "__main__":
    unittest.main()
