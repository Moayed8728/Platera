import 'package:go_router/go_router.dart';

import 'presentation/create_account_screen.dart';
import 'presentation/sign_in_screen.dart';

abstract final class AdministrationPaths {
  static const signIn = '/sign-in';
  static const createAccount = '/create-account';
  static const connection = '/connection';

  /// Screens a signed-out user may open.
  static const public = {signIn, createAccount, connection};
}

/// Routes owned by the Administration module, registered in the core router.
final administrationRoutes = <RouteBase>[
  GoRoute(
    path: AdministrationPaths.signIn,
    builder: (_, _) => const SignInScreen(),
  ),
  GoRoute(
    path: AdministrationPaths.createAccount,
    builder: (_, _) => const CreateAccountScreen(),
  ),
];
