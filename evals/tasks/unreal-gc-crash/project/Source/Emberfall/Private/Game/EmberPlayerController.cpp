#include "Game/EmberPlayerController.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "UI/EmberHUDWidget.h"

void AEmberPlayerController::BeginPlay()
{
	Super::BeginPlay();
	if (UEnhancedInputLocalPlayerSubsystem* Input = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
	{
		Input->AddMappingContext(DefaultMapping, 0);
	}
	if (IsLocalController() && HUDClass)
	{
		HUD = CreateWidget<UEmberHUDWidget>(this, HUDClass);
		HUD->AddToViewport();
	}
}

void AEmberPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	if (UEnhancedInputComponent* Enhanced = Cast<UEnhancedInputComponent>(InputComponent))
	{
		Enhanced->BindAction(PauseAction, ETriggerEvent::Started, this, &AEmberPlayerController::TogglePause);
	}
}

void AEmberPlayerController::TogglePause()
{
	SetPause(!IsPaused());
}
