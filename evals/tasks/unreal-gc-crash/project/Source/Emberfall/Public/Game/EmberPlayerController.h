#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "EmberPlayerController.generated.h"

class UInputMappingContext;
class UInputAction;
class UEmberHUDWidget;

UCLASS()
class EMBERFALL_API AEmberPlayerController : public APlayerController
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> DefaultMapping;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	TObjectPtr<UInputAction> PauseAction;

	UPROPERTY(EditDefaultsOnly, Category = "UI")
	TSubclassOf<UEmberHUDWidget> HUDClass;

private:
	void TogglePause();

	UPROPERTY()
	TObjectPtr<UEmberHUDWidget> HUD;
};
